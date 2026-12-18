#!/usr/bin/env python3
"""ProofPay verifier: check a proof document against the on-chain commitment.

Usage:
  python scripts/verifier.py --escrow 0 --proof-text "ProofPay demo proof: ..."
  python scripts/verifier.py --escrow 1 --proof-file proof.txt
  python scripts/verifier.py --escrow 0            # state only

Reads escrow state from Stellar testnet via Soroban RPC simulation
(read-only, no keys, no fees). Exit code 0 = proof matches commitment
(or state-only read succeeded), 1 = mismatch, 2 = error.
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path

from stellar_sdk import Network, SorobanServer, TransactionBuilder, scval

ROOT = Path(__file__).resolve().parent.parent
DEPLOYMENT = json.loads((ROOT / "deployment.json").read_text())
CONTRACT = DEPLOYMENT["contract_id"]
BUYER = DEPLOYMENT["buyer"]
RPC = "https://soroban-testnet.stellar.org"
PASSPHRASE = Network.TESTNET_NETWORK_PASSPHRASE


def simulate(fn, args):
    server = SorobanServer(RPC)
    acct = server.load_account(BUYER)
    tx = (
        TransactionBuilder(acct, PASSPHRASE, base_fee=100_000)
        .append_invoke_contract_function_op(CONTRACT, fn, args)
        .set_timeout(60)
        .build()
    )
    sim = server.simulate_transaction(tx)
    if sim.error:
        raise RuntimeError(f"{fn} simulation error: {sim.error}")
    return scval.to_native(sim.results[0].xdr)


def get_escrow(escrow_id):
    raw = simulate("get_escrow", [scval.to_uint64(escrow_id)])
    # struct comes back as dict; status enum as tuple (name, None)
    status = raw["status"]
    if isinstance(status, (list, tuple)):
        status = status[0]
    proof_hash = raw["proof_hash"]
    if isinstance(proof_hash, bytes):
        proof_hash = proof_hash.hex()
    def addr(v):
        return getattr(v, "address", str(v))

    return {
        "id": escrow_id,
        "buyer": addr(raw["buyer"]),
        "seller": addr(raw["seller"]),
        "token": addr(raw["token"]),
        "amount_stroops": int(raw["amount"]),
        "amount_xlm": int(raw["amount"]) / 10_000_000,
        "proof_hash_hex": proof_hash,
        "deadline_unix": int(raw["deadline"]),
        "status": str(status),
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--escrow", type=int, required=True)
    ap.add_argument("--proof-text", default=None)
    ap.add_argument("--proof-file", default=None)
    args = ap.parse_args()

    try:
        count = simulate("escrow_count", [])
        escrow = get_escrow(args.escrow)
    except Exception as e:  # noqa: BLE001
        print(json.dumps({"ok": False, "error": str(e)}, indent=2))
        return 2

    result = {
        "contract": CONTRACT,
        "network": "testnet",
        "escrow_count": int(count),
        "escrow": escrow,
    }

    proof_bytes = None
    if args.proof_text is not None:
        proof_bytes = args.proof_text.encode()
    elif args.proof_file:
        proof_bytes = Path(args.proof_file).read_bytes()

    if proof_bytes is not None:
        digest = hashlib.sha256(proof_bytes).hexdigest()
        result["proof_sha256"] = digest
        result["proof_matches_commitment"] = digest == escrow["proof_hash_hex"]
        result["ok"] = result["proof_matches_commitment"]
    else:
        result["ok"] = True

    print(json.dumps(result, indent=2))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
