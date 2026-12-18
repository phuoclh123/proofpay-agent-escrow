#!/usr/bin/env python3
"""Deploy ProofPay escrow to Stellar testnet and run a real create_escrow.

Uses Python stellar-sdk because the Rust stellar CLI cannot traverse this
machine's egress proxy. Secrets are read from the CLI identity files
(mode 600) and never printed.
"""
import hashlib
import json
import re
import time
from pathlib import Path

from stellar_sdk import (
    Asset,
    Keypair,
    Network,
    SorobanServer,
    TransactionBuilder,
    scval,
)
from stellar_sdk import xdr as stellar_xdr

RPC_URL = "https://soroban-testnet.stellar.org"
PASSPHRASE = Network.TESTNET_NETWORK_PASSPHRASE
ROOT = Path(__file__).resolve().parent.parent
WASM = ROOT / "target/wasm32v1-none/release/proofpay_escrow.wasm"
IDENTITY_DIR = Path.home() / ".config/stellar/identity"


def load_keypair(alias: str) -> Keypair:
    text = (IDENTITY_DIR / f"{alias}.toml").read_text()
    m = re.search(r'secret_key\s*=\s*"(S[A-Z2-7]{55})"', text)
    if m:
        return Keypair.from_secret(m.group(1))
    m = re.search(r'seed_phrase\s*=\s*"([^"]+)"', text)
    if m:
        return Keypair.from_mnemonic_phrase(m.group(1))
    raise SystemExit(f"secret not found for {alias}")


def submit(server: SorobanServer, kp: Keypair, ops, label: str):
    account = server.load_account(kp.public_key)
    tx = (
        TransactionBuilder(account, PASSPHRASE, base_fee=100_000)
        .set_timeout(120)
    )
    for op in ops:
        tx.append_operation(op)
    tx = tx.build()
    tx = server.prepare_transaction(tx)
    tx.sign(kp)
    resp = server.send_transaction(tx)
    print(f"{label}: submitted {resp.hash} status={resp.status}")
    for _ in range(60):
        time.sleep(2)
        got = safe_get_tx(server, resp.hash)
        if got.status != "NOT_FOUND":
            print(f"{label}: final status={got.status}")
            if got.status != "SUCCESS":
                raise SystemExit(f"{label} failed: {got.result_xdr}")
            return resp.hash, got
    raise SystemExit(f"{label}: timeout waiting for tx")


def safe_get_tx(server, tx_hash):
    for attempt in range(10):
        try:
            return server.get_transaction(tx_hash)
        except Exception as e:
            print(f"poll retry {attempt}: {type(e).__name__}")
            time.sleep(5)
    raise SystemExit("RPC unreachable while polling")


def main():
    server = SorobanServer(RPC_URL)
    print("health:", server.get_health().status)
    buyer = load_keypair("proofpay-deployer")
    seller = load_keypair("proofpay-seller")
    print("buyer:", buyer.public_key)
    print("seller:", seller.public_key)

    wasm_bytes = WASM.read_bytes()
    import hashlib as _h
    print("wasm sha256 (local file):", _h.sha256(wasm_bytes).hexdigest())

    # 1) Upload WASM
    account = server.load_account(buyer.public_key)
    tx = (
        TransactionBuilder(account, PASSPHRASE, base_fee=100_000)
        .append_upload_contract_wasm_op(wasm_bytes)
        .set_timeout(120)
        .build()
    )
    tx = server.prepare_transaction(tx)
    tx.sign(buyer)
    resp = server.send_transaction(tx)
    print("upload submitted", resp.hash)
    wasm_hash = None
    for _ in range(60):
        time.sleep(2)
        got = safe_get_tx(server, resp.hash)
        if got.status == "SUCCESS":
            rv = stellar_xdr.SCVal.from_xdr(got.return_value_xdr)
            wasm_hash = rv.bytes.sc_bytes
            print("upload SUCCESS, wasm_hash:", wasm_hash.hex())
            break
        if got.status == "FAILED":
            raise SystemExit(f"upload failed {got.result_xdr}")
    if wasm_hash is None:
        raise SystemExit("upload timeout")

    # 2) Create contract instance
    account = server.load_account(buyer.public_key)
    tx = (
        TransactionBuilder(account, PASSPHRASE, base_fee=100_000)
        .append_create_contract_op(wasm_hash, buyer.public_key)
        .set_timeout(120)
        .build()
    )
    tx = server.prepare_transaction(tx)
    tx.sign(buyer)
    resp = server.send_transaction(tx)
    print("create contract submitted", resp.hash)
    contract_id = None
    deploy_tx = resp.hash
    for _ in range(60):
        time.sleep(2)
        got = safe_get_tx(server, resp.hash)
        if got.status == "SUCCESS":
            rv = stellar_xdr.SCVal.from_xdr(got.return_value_xdr)
            contract_id = rv.address.contract_id.hash.hex()
            from stellar_sdk import StrKey
            contract_id = StrKey.encode_contract(bytes.fromhex(contract_id))
            print("deploy SUCCESS contract_id:", contract_id)
            break
        if got.status == "FAILED":
            raise SystemExit(f"deploy failed {got.result_xdr}")
    if contract_id is None:
        raise SystemExit("deploy timeout")

    # 3) create_escrow locking 10 XLM testnet via native SAC
    native_sac = Asset.native().contract_id(PASSPHRASE)
    print("native SAC:", native_sac)
    proof_doc = b"ProofPay demo proof: agent delivered dataset v1, sha256 committed"
    proof_hash = hashlib.sha256(proof_doc).digest()
    deadline = int(time.time()) + 7 * 24 * 3600
    amount = 100_000_000  # 10 XLM, 7 decimals

    account = server.load_account(buyer.public_key)
    tx = (
        TransactionBuilder(account, PASSPHRASE, base_fee=100_000)
        .append_invoke_contract_function_op(
            contract_id,
            "create_escrow",
            [
                scval.to_address(buyer.public_key),
                scval.to_address(seller.public_key),
                scval.to_address(native_sac),
                scval.to_int128(amount),
                scval.to_bytes(proof_hash),
                scval.to_uint64(deadline),
            ],
        )
        .set_timeout(120)
        .build()
    )
    tx = server.prepare_transaction(tx)
    tx.sign(buyer)
    resp = server.send_transaction(tx)
    print("create_escrow submitted", resp.hash)
    escrow_tx = resp.hash
    escrow_id = None
    for _ in range(60):
        time.sleep(2)
        got = safe_get_tx(server, resp.hash)
        if got.status == "SUCCESS":
            rv = stellar_xdr.SCVal.from_xdr(got.return_value_xdr)
            escrow_id = rv.u64.uint64
            print("create_escrow SUCCESS escrow_id:", escrow_id)
            break
        if got.status == "FAILED":
            raise SystemExit(f"create_escrow failed {got.result_xdr}")
    if escrow_id is None:
        raise SystemExit("create_escrow timeout")

    out = {
        "network": "testnet",
        "buyer": buyer.public_key,
        "seller": seller.public_key,
        "contract_id": contract_id,
        "deploy_tx": deploy_tx,
        "create_escrow_tx": escrow_tx,
        "escrow_id": escrow_id,
        "amount_stroops": amount,
        "proof_hash_hex": proof_hash.hex(),
        "deadline_unix": deadline,
        "native_sac": native_sac,
    }
    (ROOT / "deployment.json").write_text(json.dumps(out, indent=2))
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
