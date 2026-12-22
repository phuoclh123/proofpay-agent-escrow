#!/usr/bin/env python3
"""v2 in-contract attestation demo (Stellar testnet, fresh wallets).

    .venv/bin/python scripts/attested_demo.py            # use deployment-v2.json
    .venv/bin/python scripts/attested_demo.py --deploy   # upload WASM + deploy v2 first

What runs: buyer locks 1 XLM in an *attested* escrow naming a verifier
Ed25519 key + terms hash. Seller submits proof. Release before attestation
is simulated and must fail (AttestationRequired). A wrong-signer signature
must fail. The real verifier signature is submitted, the Soroban contract
itself verifies it (ed25519_verify), and only then release succeeds.

Honesty: deterministic scripts, single verifier (not quorum), testnet only.
Transcript (public keys + tx hashes only) -> docs/attested-demo-transcript.json
"""
import argparse
import hashlib
import json
import sys
import time
from pathlib import Path

from stellar_sdk import Keypair, StrKey, TransactionBuilder, scval

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from sdk.proofpay import ProofPayClient, fund_friendbot, native_sac_id  # noqa: E402
from verifier_attestation import sign_attestation, terms_hash  # noqa: E402

AMOUNT = 10_000_000  # 1 XLM
WASM = ROOT / "target/wasm32v1-none/release/proofpay_escrow.wasm"


def explorer(tx):
    return f"https://stellar.expert/explorer/testnet/tx/{tx}"


def deploy_v2(deployer: Keypair) -> dict:
    client = ProofPayClient()
    wasm_bytes = WASM.read_bytes()
    wasm_hash = hashlib.sha256(wasm_bytes).digest()
    acct = client.server.load_account(deployer.public_key)
    tx = (TransactionBuilder(acct, client.__class__.__module__ and
                             "Test SDF Network ; September 2015", base_fee=100_000)
          .append_upload_contract_wasm_op(wasm_bytes).set_timeout(180).build())
    tx = client.server.prepare_transaction(tx)
    tx.sign(deployer)
    upload_tx = client._submit_classic(tx)
    print(f"wasm uploaded {wasm_hash.hex()[:16]}… {explorer(upload_tx)}")
    import os
    from stellar_sdk import Address, Network
    from stellar_sdk import xdr as X
    salt = os.urandom(32)
    acct = client.server.load_account(deployer.public_key)
    tx = (TransactionBuilder(acct, "Test SDF Network ; September 2015",
                             base_fee=100_000)
          .append_create_contract_op(wasm_hash, deployer.public_key, salt=salt)
          .set_timeout(180).build())
    tx = client.server.prepare_transaction(tx)
    tx.sign(deployer)
    deploy_tx = client._submit_classic(tx)
    network_id = hashlib.sha256(Network.TESTNET_NETWORK_PASSPHRASE.encode()).digest()
    preimage = X.HashIDPreimage(
        type=X.EnvelopeType.ENVELOPE_TYPE_CONTRACT_ID,
        contract_id=X.HashIDPreimageContractID(
            network_id=X.Hash(network_id),
            contract_id_preimage=X.ContractIDPreimage(
                type=X.ContractIDPreimageType.CONTRACT_ID_PREIMAGE_FROM_ADDRESS,
                from_address=X.ContractIDPreimageFromAddress(
                    address=Address(deployer.public_key).to_xdr_sc_address(),
                    salt=X.Uint256(salt)))))
    contract_id = StrKey.encode_contract(hashlib.sha256(preimage.to_xdr_bytes()).digest())
    print(f"v2 contract {contract_id} deploy {explorer(deploy_tx)}")
    record = {"network": "testnet", "contract_id": contract_id,
              "wasm_hash": wasm_hash.hex(), "upload_tx": upload_tx,
              "deploy_tx": deploy_tx, "deployer": deployer.public_key,
              "explorer_contract":
                  f"https://stellar.expert/explorer/testnet/contract/{contract_id}",
              "note": "v2 attested escrow; v1 contract in deployment.json unchanged"}
    (ROOT / "deployment-v2.json").write_text(json.dumps(record, indent=2))
    return record


def expect_sim_fail(client, source, fn, args, label):
    try:
        client._simulate(source, fn, args)
    except RuntimeError as e:
        print(f"{label}: correctly rejected ({str(e)[:120]})")
        return str(e)
    raise AssertionError(f"{label}: simulation unexpectedly succeeded")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--deploy", action="store_true")
    args = ap.parse_args()

    buyer, seller, verifier = Keypair.random(), Keypair.random(), Keypair.random()
    fund_friendbot(buyer)
    fund_friendbot(seller)
    if args.deploy or not (ROOT / "deployment-v2.json").exists():
        record = deploy_v2(buyer)
    else:
        record = json.loads((ROOT / "deployment-v2.json").read_text())
    client = ProofPayClient(contract_id=record["contract_id"])
    print(f"v2 contract {record['contract_id']}")

    digest = hashlib.sha256(b"attested dataset v1 delivered").digest()
    deadline = int(time.time()) + 3600
    terms = terms_hash(record["contract_id"], buyer.public_key, seller.public_key,
                       native_sac_id(), AMOUNT, digest.hex(), deadline)
    escrow_id, create_tx = client.create_escrow_attested(
        buyer, seller.public_key, AMOUNT, digest, deadline,
        verifier.public_key, terms)
    print(f"attested escrow #{escrow_id} locked: {explorer(create_tx)}")
    proof_tx = client.submit_proof(seller, escrow_id, digest)
    print(f"proof submitted: {explorer(proof_tx)}")

    release_args = [scval.to_address(buyer.public_key), scval.to_uint64(escrow_id)]
    err1 = expect_sim_fail(client, buyer.public_key, "release", release_args,
                           "release before attestation")
    attacker = Keypair.random()
    bad_sig = sign_attestation(attacker, escrow_id, terms)
    err2 = expect_sim_fail(client, buyer.public_key, "submit_attestation",
                           [scval.to_uint64(escrow_id), scval.to_bytes(bad_sig)],
                           "wrong-signer attestation")

    sig = sign_attestation(verifier, escrow_id, terms)
    attest_tx = client.submit_attestation(buyer, escrow_id, sig)
    print(f"attestation verified in-contract: {explorer(attest_tx)}")
    state = client.get_escrow(buyer.public_key, escrow_id)
    assert state["attested"] is True, state
    release_tx = client.release(buyer, escrow_id)
    state = client.get_escrow(buyer.public_key, escrow_id)
    assert state["status"] == "Released", state
    print(f"released after attestation: {explorer(release_tx)}")

    transcript = {
        "honesty": "Deterministic scripts, single verifier (not quorum), testnet only.",
        "contract_v2": record["contract_id"], "wasm_hash": record["wasm_hash"],
        "buyer": buyer.public_key, "seller": seller.public_key,
        "verifier": verifier.public_key, "escrow_id": escrow_id,
        "create_tx": create_tx, "submit_proof_tx": proof_tx,
        "release_before_attestation_rejected": err1[:200],
        "wrong_signer_rejected": err2[:200],
        "submit_attestation_tx": attest_tx, "release_tx": release_tx,
        "final_status": "Released", "attested": True,
    }
    out = ROOT / "docs/attested-demo-transcript.json"
    out.write_text(json.dumps(transcript, indent=2))
    print(f"transcript -> {out.relative_to(ROOT)}")
    print("ATTESTED DEMO PASS")


if __name__ == "__main__":
    main()
