#!/usr/bin/env python3
"""Deploy ProofPay (wasm already uploaded) + create_escrow on testnet.

Polls Horizon REST for tx success because Soroban RPC getTransaction
lags badly through this machine's proxy. Return values parsed from
Horizon result_xdr.
"""
import hashlib
import json
import re
import time
from pathlib import Path

import requests
from stellar_sdk import (
    Asset, Keypair, Network, SorobanServer, StrKey, TransactionBuilder, scval,
)
from stellar_sdk import xdr as X

RPC_URL = "https://soroban-testnet.stellar.org"
HORIZON = "https://horizon-testnet.stellar.org"
PASSPHRASE = Network.TESTNET_NETWORK_PASSPHRASE
ROOT = Path(__file__).resolve().parent.parent
WASM_HASH = bytes.fromhex(
    "3f637ec55093d474b63e9cb7d28ee60d2241770927f8c2842f29a14948f60fd5"
)
IDENTITY_DIR = Path.home() / ".config/stellar/identity"


def load_keypair(alias):
    text = (IDENTITY_DIR / f"{alias}.toml").read_text()
    m = re.search(r'seed_phrase\s*=\s*"([^"]+)"', text)
    return Keypair.from_mnemonic_phrase(m.group(1))


def horizon_wait(tx_hash, label):
    for i in range(90):
        try:
            r = requests.get(f"{HORIZON}/transactions/{tx_hash}", timeout=20)
            if r.status_code == 200:
                d = r.json()
                print(label, "horizon successful=", d["successful"], "ledger=", d["ledger"])
                if not d["successful"]:
                    raise SystemExit(f"{label} failed on-chain")
                return d
        except requests.RequestException as e:
            print(label, "horizon poll retry", type(e).__name__)
        time.sleep(3)
    raise SystemExit(f"{label} horizon timeout")


def return_scval(horizon_tx):
    result = X.TransactionResult.from_xdr(horizon_tx["result_xdr"])
    op = result.result.results[0].tr.invoke_host_function_result
    return op.success


def send(server, kp, build_fn, label):
    for attempt in range(5):
        try:
            account = server.load_account(kp.public_key)
            tx = build_fn(TransactionBuilder(account, PASSPHRASE, base_fee=100_000))
            tx = tx.set_timeout(180).build()
            tx = server.prepare_transaction(tx)
            tx.sign(kp)
            resp = server.send_transaction(tx)
            print(label, "submitted", resp.hash, resp.status)
            return resp.hash
        except Exception as e:
            print(label, "send retry", attempt, type(e).__name__, str(e)[:200])
            time.sleep(8)
    raise SystemExit(f"{label} could not submit")


def main():
    server = SorobanServer(RPC_URL)
    buyer = load_keypair("proofpay-deployer")
    seller = load_keypair("proofpay-seller")
    print("buyer", buyer.public_key)
    print("seller", seller.public_key)

    deploy_tx = send(
        server, buyer,
        lambda b: b.append_create_contract_op(WASM_HASH, buyer.public_key),
        "deploy",
    )
    d = horizon_wait(deploy_tx, "deploy")
    rv = return_scval(d)
    contract_id = StrKey.encode_contract(rv.hash)
    print("CONTRACT_ID", contract_id)

    native_sac = Asset.native().contract_id(PASSPHRASE)
    proof_hash = hashlib.sha256(
        b"ProofPay demo proof: agent delivered dataset v1, sha256 committed"
    ).digest()
    deadline = int(time.time()) + 7 * 24 * 3600
    amount = 100_000_000
    escrow_tx = send(
        server, buyer,
        lambda b: b.append_invoke_contract_function_op(
            contract_id, "create_escrow",
            [
                scval.to_address(buyer.public_key),
                scval.to_address(seller.public_key),
                scval.to_address(native_sac),
                scval.to_int128(amount),
                scval.to_bytes(proof_hash),
                scval.to_uint64(deadline),
            ],
        ),
        "create_escrow",
    )
    d = horizon_wait(escrow_tx, "create_escrow")
    rv = return_scval(d)
    escrow_id = int.from_bytes(rv.hash[-8:], "big") if hasattr(rv, "hash") else rv.u64.uint64
    print("ESCROW_ID", escrow_id)

    out = {
        "network": "testnet",
        "buyer": buyer.public_key,
        "seller": seller.public_key,
        "contract_id": contract_id,
        "wasm_hash": WASM_HASH.hex(),
        "upload_tx": "c6026998f8d7a03c1cd9173d272e52ba2b559d675623163cb27b89f7cc91bf6b",
        "deploy_tx": deploy_tx,
        "create_escrow_tx": escrow_tx,
        "escrow_id": escrow_id,
        "amount_stroops": amount,
        "amount_xlm_testnet": 10,
        "proof_hash_hex": proof_hash.hex(),
        "deadline_unix": deadline,
        "native_sac": native_sac,
        "explorer_contract": f"https://stellar.expert/explorer/testnet/contract/{contract_id}",
        "explorer_create_escrow_tx": f"https://stellar.expert/explorer/testnet/tx/{escrow_tx}",
    }
    (ROOT / "deployment.json").write_text(json.dumps(out, indent=2))
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
