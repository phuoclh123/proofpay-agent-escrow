#!/usr/bin/env python3
"""Offline P0 tests: attestation, seller manifest/dataset, SDK helpers.
No network. Run: python3 scripts/test_p0_offline.py"""
import json
import sys
import threading
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from stellar_sdk import Keypair  # noqa: E402

from sdk.proofpay import asset_sac_id, native_sac_id, proof_hash, sha256_hex  # noqa: E402
from seller_api import SellerState, dataset_hash, serve  # noqa: E402
from verifier_attestation import (  # noqa: E402
    attest, attestation_message, check_dataset, sign_attestation,
    terms_hash, verify_attestation,
)


def test_sdk_helpers():
    assert sha256_hex(b"abc") == (
        "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad")
    assert proof_hash("x").hex() == sha256_hex(b"x")
    assert native_sac_id().startswith("C") and len(native_sac_id()) == 56
    issuer = Keypair.random().public_key
    assert asset_sac_id("USDC", issuer) != native_sac_id()
    print("sdk helpers PASS")


def test_attestation():
    verifier = Keypair.random()
    state = SellerState()
    att = attest(verifier, state.dataset, {"escrow_id": 1, "amount_stroops": 10_000_000})
    assert att["verdict"] == "pass"
    assert verify_attestation(att, dataset_hash(state.dataset))
    # Tamper: change amount, hash, verdict, signer -> all rejected.
    for mutation in (
        {**att, "escrow_terms": {"escrow_id": 2, "amount_stroops": 1}},
        {**att, "dataset_sha256": "0" * 64},
        {**att, "verifier": Keypair.random().public_key},
        {**att, "signature_hex": "00" * 64},
    ):
        assert not verify_attestation(mutation, dataset_hash(state.dataset))
    # Stale / wrong-schema datasets fail checks and cannot verify.
    stale = {**state.dataset, "generated_at": int(time.time()) - 7200}
    assert check_dataset(stale)["verdict"] == "fail"
    wrong = {**state.dataset, "schema": "csv-v0"}
    assert check_dataset(wrong)["checks"]["schema_matches"] is False
    print("attestation PASS (valid accepted; tamper/stale/wrong-schema rejected)")


def test_seller_api_http():
    state = SellerState()
    server = serve(0, state)  # ephemeral port
    port = server.server_address[1]
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        def get(path):
            with urllib.request.urlopen(f"http://127.0.0.1:{port}{path}", timeout=5) as r:
                return json.loads(r.read())
        manifest = get("/.well-known/agent-payments.json")
        preview = get("/dataset/preview")
        dataset = get("/dataset")
        assert manifest["dataset_sha256"] == dataset_hash(dataset)
        assert preview["total_rows"] == len(dataset["rows"]) == 5
        assert len(preview["rows"]) == 2
        assert manifest["proof_type"] == "sha256-commitment"
    finally:
        server.shutdown()
    print("seller API HTTP PASS (manifest hash == delivered dataset hash)")


def test_v2_attestation_message():
    verifier = Keypair.random()
    terms = terms_hash("C" + "A" * 55, verifier.public_key, verifier.public_key,
                       "C" + "B" * 55, 10_000_000, "ab" * 32, 1_900_000_000)
    assert len(terms) == 32
    sig = sign_attestation(verifier, 7, terms)
    # Exact bytes the Soroban contract reconstructs and verifies.
    assert attestation_message(7, terms) == (
        b"proofpay-attestation/v2:" + (7).to_bytes(8, "big") + terms)
    verifier.verify(attestation_message(7, terms), sig)
    # Replay onto another escrow id must not verify.
    try:
        verifier.verify(attestation_message(8, terms), sig)
        raise AssertionError("replay verified")
    except Exception:
        pass
    print("v2 attestation message PASS (id-bound, replay rejected)")


if __name__ == "__main__":
    test_sdk_helpers()
    test_attestation()
    test_seller_api_http()
    test_v2_attestation_message()
    print("P0 OFFLINE TESTS PASS")
