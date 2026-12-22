#!/usr/bin/env python3
"""Signed verifier attestation (Ed25519) for dataset delivery.

Layer-3 check the hash alone cannot do: a verifier inspects the delivered
dataset (schema, freshness, row count, sample sanity), then signs an
attestation binding {dataset_sha256, checks, verdict, timestamp}. The buyer
verifies the signature against the verifier's Stellar public key before
releasing escrow funds. Tampering with any field breaks verification.

Honest scope: attestation is enforced by buyer policy today, not inside the
Soroban contract (contract enforces hash equality + roles + deadline).
A single demo verifier is not a quorum; verifier collusion is in the
threat model (docs/THREAT-MODEL.md).
"""
import hashlib
import json
import time

from stellar_sdk import Keypair

REQUIRED_FIELDS = {"symbol", "price_usd", "volume_24h", "source"}


def canonical_bytes(payload: dict) -> bytes:
    return json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()


def check_dataset(dataset: dict, required_schema: str = "dataset-v1",
                  max_age_s: int = 3600, min_rows: int = 3,
                  now: int | None = None) -> dict:
    now = now or int(time.time())
    rows = dataset.get("rows") or []
    checks = {
        "schema_matches": dataset.get("schema") == required_schema,
        "fresh": 0 <= now - int(dataset.get("generated_at", 0)) <= max_age_s,
        "min_rows": len(rows) >= min_rows,
        "row_fields_complete": bool(rows) and all(REQUIRED_FIELDS <= set(r) for r in rows),
        "prices_positive": bool(rows) and all(float(r["price_usd"]) > 0 for r in rows),
    }
    return {"checks": checks, "verdict": "pass" if all(checks.values()) else "fail"}


def attest(verifier: Keypair, dataset: dict, escrow_terms: dict,
           required_schema: str = "dataset-v1", max_age_s: int = 3600) -> dict:
    result = check_dataset(dataset, required_schema, max_age_s)
    body = {
        "type": "proofpay-verifier-attestation/v1",
        "verifier": verifier.public_key,
        "dataset_sha256": hashlib.sha256(canonical_bytes(dataset)).hexdigest(),
        "escrow_terms": escrow_terms,
        "checks": result["checks"],
        "verdict": result["verdict"],
        "attested_at": int(time.time()),
    }
    signature = verifier.sign(canonical_bytes(body))
    return {**body, "signature_hex": signature.hex()}


def verify_attestation(attestation: dict, expected_dataset_sha256: str) -> bool:
    """True only if signature is valid, verdict is pass, and hash matches."""
    try:
        body = {k: v for k, v in attestation.items() if k != "signature_hex"}
        if body.get("verdict") != "pass":
            return False
        if body.get("dataset_sha256") != expected_dataset_sha256:
            return False
        Keypair.from_public_key(body["verifier"]).verify(
            canonical_bytes(body), bytes.fromhex(attestation["signature_hex"]))
        return True
    except Exception:
        return False


if __name__ == "__main__":
    from seller_api import build_dataset, dataset_hash

    verifier = Keypair.random()
    dataset = build_dataset(int(time.time()))
    att = attest(verifier, dataset, {"amount_stroops": 10_000_000, "asset": "XLM"})
    print(json.dumps(att, indent=2))
    assert verify_attestation(att, dataset_hash(dataset)), "valid attestation rejected"
    tampered = {**att, "verdict": "pass", "dataset_sha256": "0" * 64}
    assert not verify_attestation(tampered, dataset_hash(dataset)), "tamper not detected"
    stale = build_dataset(int(time.time()) - 7200)
    stale_att = attest(verifier, stale, {"amount_stroops": 10_000_000, "asset": "XLM"})
    assert stale_att["verdict"] == "fail"
    assert not verify_attestation(stale_att, dataset_hash(stale))
    print("ATTESTATION DEMO PASS: valid accepted, tampered + stale rejected")
