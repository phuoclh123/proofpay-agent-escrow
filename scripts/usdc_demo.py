#!/usr/bin/env python3
"""Circle USDC (Stellar testnet) attested escrow demo.

    .venv/bin/python scripts/usdc_demo.py --setup   # wallets + trustlines, print faucet address
    # -> open https://faucet.circle.com, network Stellar Testnet, token USDC,
    #    paste the buyer address, complete CAPTCHA (no public API exists)
    .venv/bin/python scripts/usdc_demo.py --run     # attested escrow in real Circle testnet USDC

Circle's faucet is a web form with CAPTCHA and no public API for Stellar
(Stellar docs x402 quickstart), so funding cannot be automated honestly;
everything before/after that one step is scripted here. Secrets for the
disposable testnet wallets live only in .keys/usdc-demo.json (mode 600).
"""
import argparse
import hashlib
import json
import os
import sys
import time
from pathlib import Path

import requests
from stellar_sdk import Keypair

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from sdk.proofpay import ProofPayClient, asset_sac_id, fund_friendbot  # noqa: E402
from verifier_attestation import sign_attestation, terms_hash  # noqa: E402

USDC_ISSUER = "GBBD47IF6LWK7P7MDEVSCWR7DPUWV3NY3DTQEVFL4NAT4AQH3ZLLFLA5"  # Circle testnet
USDC_SAC = "CBIELTK6YBZJU5UP2WWQEUCYKLPU6AUNZ2BQ4WWFEIE3USCIHMXQDAMA"
KEYS = ROOT / ".keys" / "usdc-demo.json"
AMOUNT = 10_000_000  # 1 USDC (7dp)


def explorer(tx):
    return f"https://stellar.expert/explorer/testnet/tx/{tx}"


def usdc_balance(public: str) -> float:
    r = requests.get(f"https://horizon-testnet.stellar.org/accounts/{public}", timeout=20)
    if r.status_code != 200:
        return 0.0
    for b in r.json()["balances"]:
        if b.get("asset_code") == "USDC" and b.get("asset_issuer") == USDC_ISSUER:
            return float(b["balance"])
    return 0.0


def setup():
    assert asset_sac_id("USDC", USDC_ISSUER) == USDC_SAC, "SAC id mismatch"
    buyer, seller, verifier = Keypair.random(), Keypair.random(), Keypair.random()
    fund_friendbot(buyer)
    fund_friendbot(seller)
    client = ProofPayClient()
    print("trustline buyer:", explorer(client.add_trustline(buyer, "USDC", USDC_ISSUER)))
    print("trustline seller:", explorer(client.add_trustline(seller, "USDC", USDC_ISSUER)))
    KEYS.parent.mkdir(exist_ok=True)
    os.chmod(KEYS.parent, 0o700)
    KEYS.write_text(json.dumps({
        "buyer_secret": buyer.secret, "seller_secret": seller.secret,
        "verifier_secret": verifier.secret,
        "buyer": buyer.public_key, "seller": seller.public_key,
        "verifier": verifier.public_key,
        "note": "disposable Stellar testnet only, no real value",
    }, indent=2))
    os.chmod(KEYS, 0o600)
    print(f"buyer (fund this at https://faucet.circle.com -> Stellar Testnet -> USDC):")
    print(buyer.public_key)
    print(f"seller: {seller.public_key}")
    print("then run: .venv/bin/python scripts/usdc_demo.py --run")


def run():
    data = json.loads(KEYS.read_text())
    buyer = Keypair.from_secret(data["buyer_secret"])
    seller = Keypair.from_secret(data["seller_secret"])
    verifier = Keypair.from_secret(data["verifier_secret"])
    bal = usdc_balance(buyer.public_key)
    print(f"buyer Circle testnet USDC balance: {bal}")
    if bal < 1:
        print("WAITING: fund buyer via https://faucet.circle.com "
              f"(Stellar Testnet, USDC) -> {buyer.public_key}")
        return 2
    record = json.loads((ROOT / "deployment-v2.json").read_text())
    client = ProofPayClient(contract_id=record["contract_id"])
    digest = hashlib.sha256(b"usdc attested dataset v1 delivered").digest()
    deadline = int(time.time()) + 3600
    terms = terms_hash(record["contract_id"], buyer.public_key, seller.public_key,
                       USDC_SAC, AMOUNT, digest.hex(), deadline)
    escrow_id, create_tx = client.create_escrow_attested(
        buyer, seller.public_key, AMOUNT, digest, deadline,
        verifier.public_key, terms, token_sac=USDC_SAC)
    print(f"USDC attested escrow #{escrow_id} locked 1 USDC: {explorer(create_tx)}")
    proof_tx = client.submit_proof(seller, escrow_id, digest)
    sig = sign_attestation(verifier, escrow_id, terms)
    attest_tx = client.submit_attestation(buyer, escrow_id, sig)
    release_tx = client.release(buyer, escrow_id)
    state = client.get_escrow(buyer.public_key, escrow_id)
    assert state["status"] == "Released" and state["attested"] is True, state
    print(f"released 1 Circle testnet USDC to seller: {explorer(release_tx)}")
    print(f"seller USDC balance now: {usdc_balance(seller.public_key)}")
    transcript = {
        "asset": "Circle USDC on Stellar testnet", "issuer": USDC_ISSUER,
        "sac": USDC_SAC, "contract_v2": record["contract_id"],
        "buyer": buyer.public_key, "seller": seller.public_key,
        "verifier": verifier.public_key, "escrow_id": escrow_id,
        "amount_usdc": 1, "create_tx": create_tx, "submit_proof_tx": proof_tx,
        "submit_attestation_tx": attest_tx, "release_tx": release_tx,
        "final_status": "Released", "attested_in_contract": True,
    }
    out = ROOT / "docs/usdc-demo-transcript.json"
    out.write_text(json.dumps(transcript, indent=2))
    print(f"transcript -> {out.relative_to(ROOT)}")
    print("USDC DEMO PASS")
    return 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--setup", action="store_true")
    ap.add_argument("--run", action="store_true")
    a = ap.parse_args()
    if a.setup:
        setup()
    elif a.run:
        sys.exit(run())
    else:
        ap.print_help()
