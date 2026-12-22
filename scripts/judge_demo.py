#!/usr/bin/env python3
"""One-command judge demo — no author keys needed.

    .venv/bin/python scripts/judge_demo.py            # XLM escrow + refund
    .venv/bin/python scripts/judge_demo.py --sac      # + non-native SAC escrow

What actually runs (all Stellar testnet, fresh disposable wallets):
  1. Buyer + seller + verifier keypairs are generated and Friendbot-funded.
  2. A real seller HTTP API starts locally; buyer fetches the discovery
     manifest (/.well-known/agent-payments.json) and a free preview.
  3. Buyer policy checks schema/freshness/price, then locks 1 XLM in the
     deployed ProofPay contract committing to the manifest dataset hash.
  4. Seller delivers the full dataset over HTTP and submits proof on-chain.
  5. Verifier checks the dataset and signs an Ed25519 attestation; buyer
     verifies signature + hash, and only then releases. Seller is paid.
  6. Refund branch: a second escrow with a short deadline is refunded.
  7. --sac: same escrow flow in a non-native SAC asset (PPUSD test asset
     issued by a disposable issuer). This proves the exact code path a
     USDC escrow uses; it is NOT Circle USDC and is never labelled as such.

Honesty: buyer/seller/verifier are deterministic scripts with explicit
policy, not autonomous LLM agents. No traction/revenue claim.
Transcript (public keys + tx hashes only, no secrets) is written to
docs/judge-demo-transcript.json.
"""
import argparse
import hashlib
import json
import sys
import threading
import time
from pathlib import Path

import requests
from stellar_sdk import Keypair

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from sdk.proofpay import ProofPayClient, asset_sac_id, fund_friendbot  # noqa: E402
from seller_api import SellerState, canonical_bytes, dataset_hash, serve  # noqa: E402
from verifier_attestation import attest, verify_attestation  # noqa: E402

AMOUNT = 10_000_000  # 1 XLM / 1 PPUSD (7dp)


def explorer(tx):
    return f"https://stellar.expert/explorer/testnet/tx/{tx}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sac", action="store_true",
                    help="also run a non-native SAC (PPUSD test asset) escrow")
    ap.add_argument("--port", type=int, default=8791)
    args = ap.parse_args()

    client = ProofPayClient()
    buyer, seller, verifier = Keypair.random(), Keypair.random(), Keypair.random()
    print("funding fresh buyer/seller via Friendbot (testnet)...")
    fund_friendbot(buyer)
    fund_friendbot(seller)
    transcript = {
        "honesty": "Deterministic policy scripts, not autonomous LLM agents. "
                   "Fresh disposable testnet wallets; settlement txs are real.",
        "contract": client.contract_id,
        "buyer": buyer.public_key, "seller": seller.public_key,
        "verifier": verifier.public_key,
    }

    # --- seller API over real HTTP -------------------------------------
    state = SellerState(price_stroops=AMOUNT, asset="XLM")
    server = serve(args.port, state)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{args.port}"
    manifest = requests.get(f"{base}/.well-known/agent-payments.json", timeout=10).json()
    preview = requests.get(f"{base}/dataset/preview", timeout=10).json()
    print(f"manifest: schema={manifest['schema']} price={manifest['price_stroops']} stroops "
          f"hash={manifest['dataset_sha256'][:16]}… preview rows={len(preview['rows'])}")
    assert manifest["schema"] == "dataset-v1"
    assert int(time.time()) - manifest["generated_at"] <= 3600, "stale dataset"
    assert manifest["price_stroops"] <= AMOUNT, "over budget"
    transcript["manifest"] = manifest

    # --- lock -> deliver -> attest -> release ---------------------------
    digest = bytes.fromhex(manifest["dataset_sha256"])
    escrow_id, create_tx = client.create_escrow(
        buyer, seller.public_key, AMOUNT, digest, int(time.time()) + 3600)
    print(f"escrow #{escrow_id} locked 1 XLM: {explorer(create_tx)}")
    assert client.get_escrow(buyer.public_key, escrow_id)["status"] == "Funded"

    dataset = requests.get(f"{base}/dataset", timeout=10).json()
    assert dataset_hash(dataset) == manifest["dataset_sha256"], "delivered != committed"
    proof_tx = client.submit_proof(seller, escrow_id, digest)
    print(f"seller submitted proof: {explorer(proof_tx)}")

    attestation = attest(verifier, dataset,
                         {"escrow_id": escrow_id, "amount_stroops": AMOUNT, "asset": "XLM"})
    assert attestation["verdict"] == "pass", attestation
    assert verify_attestation(attestation, manifest["dataset_sha256"])
    print(f"verifier attestation signed + verified (verdict={attestation['verdict']})")
    transcript["attestation"] = attestation

    release_tx = client.release(buyer, escrow_id)
    assert client.get_escrow(buyer.public_key, escrow_id)["status"] == "Released"
    print(f"released to seller: {explorer(release_tx)}")
    transcript["release_path"] = {
        "escrow_id": escrow_id, "create_tx": create_tx,
        "submit_proof_tx": proof_tx, "release_tx": release_tx,
        "final_status": "Released",
    }

    # --- refund branch ---------------------------------------------------
    refund_digest = hashlib.sha256(b"judge-demo refund proof").digest()
    deadline = int(time.time()) + 75
    rid, rcreate_tx = client.create_escrow(
        buyer, seller.public_key, AMOUNT, refund_digest, deadline)
    print(f"refund escrow #{rid} locked, deadline in ~75s: {explorer(rcreate_tx)}")
    wait = deadline - int(time.time()) + 12
    if wait > 0:
        print(f"waiting {wait}s past deadline...")
        time.sleep(wait)
    refund_tx = client.refund(buyer, rid)
    assert client.get_escrow(buyer.public_key, rid)["status"] == "Refunded"
    print(f"refunded to buyer: {explorer(refund_tx)}")
    transcript["refund_path"] = {
        "escrow_id": rid, "create_tx": rcreate_tx,
        "refund_tx": refund_tx, "final_status": "Refunded",
    }

    # --- optional non-native SAC escrow (USDC code path) -----------------
    if args.sac:
        issuer = Keypair.random()
        fund_friendbot(issuer)
        code = "PPUSD"
        sac = asset_sac_id(code, issuer.public_key)
        print(f"SAC path: issuing {code} test asset (NOT Circle USDC), sac={sac}")
        client.deploy_sac(issuer, code, issuer.public_key)
        client.add_trustline(buyer, code, issuer.public_key)
        client.add_trustline(seller, code, issuer.public_key)
        client.pay_asset(issuer, buyer.public_key, code, issuer.public_key, "10")
        sid, screate = client.create_escrow(
            buyer, seller.public_key, AMOUNT, digest, int(time.time()) + 3600,
            token_sac=sac)
        sproof = client.submit_proof(seller, sid, digest)
        srelease = client.release(buyer, sid)
        assert client.get_escrow(buyer.public_key, sid)["status"] == "Released"
        print(f"SAC escrow #{sid} released 1 {code}: {explorer(srelease)}")
        transcript["sac_path"] = {
            "asset": f"{code} (project-issued test asset, not Circle USDC)",
            "issuer": issuer.public_key, "sac_contract": sac,
            "escrow_id": sid, "create_tx": screate,
            "submit_proof_tx": sproof, "release_tx": srelease,
            "final_status": "Released",
            "note": "Same token parameter a USDC SAC escrow uses; Circle testnet "
                    "USDC faucet is not automated, so no USDC claim is made.",
        }

    server.shutdown()
    out = ROOT / "docs" / "judge-demo-transcript.json"
    out.write_text(json.dumps(transcript, indent=2))
    print(f"transcript -> {out.relative_to(ROOT)}")
    print("JUDGE DEMO PASS")


if __name__ == "__main__":
    main()
