#!/usr/bin/env python3
"""End-to-end test on Stellar testnet: happy path + refund path.

Creates two 1 XLM testnet escrows on the deployed contract:
  A) create -> submit_proof -> release   (assert status Released)
  B) create (short deadline) -> wait -> refund (assert status Refunded)

Uses the assistant-managed testnet identities in
~/.config/stellar/identity/proofpay-{deployer,seller}.toml.
Testnet only; no real funds. Writes results to e2e-results.json.
"""
import hashlib
import json
import re
import time
from pathlib import Path

import requests
from stellar_sdk import Asset, Keypair, Network, SorobanServer, TransactionBuilder, scval

ROOT = Path(__file__).resolve().parent.parent
DEPLOYMENT = json.loads((ROOT / "deployment.json").read_text())
CONTRACT = DEPLOYMENT["contract_id"]
PASSPHRASE = Network.TESTNET_NETWORK_PASSPHRASE
SERVER = SorobanServer("https://soroban-testnet.stellar.org")
NATIVE_SAC = Asset.native().contract_id(PASSPHRASE)
AMOUNT = 10_000_000  # 1 XLM testnet


def load(alias):
    text = (Path.home() / f".config/stellar/identity/{alias}.toml").read_text()
    return Keypair.from_mnemonic_phrase(
        re.search(r'seed_phrase\s*=\s*"([^"]+)"', text).group(1)
    )


BUYER = load("proofpay-deployer")
SELLER = load("proofpay-seller")


def invoke(signer, fn, args):
    acct = SERVER.load_account(signer.public_key)
    tx = (
        TransactionBuilder(acct, PASSPHRASE, base_fee=100_000)
        .append_invoke_contract_function_op(CONTRACT, fn, args)
        .set_timeout(180)
        .build()
    )
    tx = SERVER.prepare_transaction(tx)
    tx.sign(signer)
    resp = SERVER.send_transaction(tx)
    for _ in range(60):
        r = requests.get(
            f"https://horizon-testnet.stellar.org/transactions/{resp.hash}", timeout=20
        )
        if r.status_code == 200:
            assert r.json()["successful"], f"{fn} tx failed: {resp.hash}"
            print(f"{fn}: OK {resp.hash}")
            return resp.hash
        time.sleep(3)
    raise SystemExit(f"timeout waiting for {fn} {resp.hash}")


def simulate(fn, args):
    acct = SERVER.load_account(BUYER.public_key)
    tx = (
        TransactionBuilder(acct, PASSPHRASE, base_fee=100_000)
        .append_invoke_contract_function_op(CONTRACT, fn, args)
        .set_timeout(60)
        .build()
    )
    sim = SERVER.simulate_transaction(tx)
    assert not sim.error, sim.error
    return scval.to_native(sim.results[0].xdr)


def status_of(escrow_id):
    raw = simulate("get_escrow", [scval.to_uint64(escrow_id)])
    s = raw["status"]
    return s[0] if isinstance(s, (list, tuple)) else str(s)


def create(proof_text, deadline):
    proof_hash = hashlib.sha256(proof_text.encode()).digest()
    tx = invoke(
        BUYER,
        "create_escrow",
        [
            scval.to_address(BUYER.public_key),
            scval.to_address(SELLER.public_key),
            scval.to_address(NATIVE_SAC),
            scval.to_int128(AMOUNT),
            scval.to_bytes(proof_hash),
            scval.to_uint64(deadline),
        ],
    )
    escrow_id = int(simulate("escrow_count", [])) - 1
    return escrow_id, proof_hash, tx


def main():
    results = {"contract": CONTRACT, "network": "testnet"}

    # A) happy path
    proof_a = f"ProofPay e2e happy proof {int(time.time())}"
    id_a, hash_a, tx_create_a = create(proof_a, int(time.time()) + 3600)
    assert status_of(id_a) == "Funded"
    tx_proof_a = invoke(
        SELLER, "submit_proof",
        [scval.to_address(SELLER.public_key), scval.to_uint64(id_a), scval.to_bytes(hash_a)],
    )
    assert status_of(id_a) == "ProofSubmitted"
    tx_release_a = invoke(
        BUYER, "release",
        [scval.to_address(BUYER.public_key), scval.to_uint64(id_a)],
    )
    assert status_of(id_a) == "Released"
    results["happy"] = {
        "escrow_id": id_a, "create_tx": tx_create_a,
        "submit_proof_tx": tx_proof_a, "release_tx": tx_release_a,
        "final_status": "Released",
    }
    print(f"happy path escrow {id_a}: PASS")

    # B) refund path (deadline ~75s out, then wait past it)
    proof_b = f"ProofPay e2e refund proof {int(time.time())}"
    deadline_b = int(time.time()) + 75
    id_b, _hash_b, tx_create_b = create(proof_b, deadline_b)
    assert status_of(id_b) == "Funded"
    wait = deadline_b - int(time.time()) + 12
    if wait > 0:
        print(f"waiting {wait}s for refund deadline...")
        time.sleep(wait)
    tx_refund_b = invoke(
        BUYER, "refund",
        [scval.to_address(BUYER.public_key), scval.to_uint64(id_b)],
    )
    assert status_of(id_b) == "Refunded"
    results["refund"] = {
        "escrow_id": id_b, "create_tx": tx_create_b,
        "refund_tx": tx_refund_b, "final_status": "Refunded",
    }
    print(f"refund path escrow {id_b}: PASS")

    results["escrow_count"] = int(simulate("escrow_count", []))
    (ROOT / "e2e-results.json").write_text(json.dumps(results, indent=2))
    print(json.dumps(results, indent=2))
    print("E2E PASS")


if __name__ == "__main__":
    main()
