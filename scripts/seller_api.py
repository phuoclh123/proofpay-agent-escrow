#!/usr/bin/env python3
"""Seller dataset API — a real HTTP service a buyer agent can call.

Endpoints:
  GET /.well-known/agent-payments.json  discovery manifest (terms, schema, proof hash)
  GET /dataset/preview                  first 2 rows (free sample)
  GET /dataset                          full dataset-v1 payload
  GET /health

The manifest publishes SHA-256 of the canonical full-dataset JSON, so the
buyer can commit to that hash in the escrow *before* paying. This is a demo
seller run by the project (deterministic sample data), not a third-party
marketplace; the HTTP call, schema/freshness checks and hash are real.

Run standalone:  python3 scripts/seller_api.py --port 8791
"""
import argparse
import hashlib
import json
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

SCHEMA = "dataset-v1"
ROWS = [
    {"symbol": "XLM", "price_usd": "0.1123", "volume_24h": 18234001, "source": "demo-feed"},
    {"symbol": "USDC", "price_usd": "1.0000", "volume_24h": 912300455, "source": "demo-feed"},
    {"symbol": "BTC", "price_usd": "97410.50", "volume_24h": 38120455311, "source": "demo-feed"},
    {"symbol": "ETH", "price_usd": "3412.08", "volume_24h": 14930288412, "source": "demo-feed"},
    {"symbol": "SOL", "price_usd": "214.66", "volume_24h": 2903847551, "source": "demo-feed"},
]


def build_dataset(generated_at: int) -> dict:
    return {"schema": SCHEMA, "generated_at": generated_at, "rows": ROWS}


def canonical_bytes(payload: dict) -> bytes:
    return json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()


def dataset_hash(payload: dict) -> str:
    return hashlib.sha256(canonical_bytes(payload)).hexdigest()


class SellerState:
    """Dataset is fixed at server start so manifest hash == delivered hash."""

    def __init__(self, price_stroops: int = 10_000_000, asset: str = "XLM"):
        self.dataset = build_dataset(int(time.time()))
        self.price_stroops = price_stroops
        self.asset = asset

    def manifest(self, base_url: str) -> dict:
        return {
            "seller": "proofpay-demo-seller",
            "service": "dataset procurement",
            "schema": SCHEMA,
            "price_stroops": self.price_stroops,
            "asset": self.asset,
            "proof_type": "sha256-commitment",
            "dataset_sha256": dataset_hash(self.dataset),
            "generated_at": self.dataset["generated_at"],
            "endpoints": {
                "preview": f"{base_url}/dataset/preview",
                "dataset": f"{base_url}/dataset",
            },
            "settlement": "ProofPay escrow on Stellar testnet; seller submits "
                          "dataset_sha256 as proof, buyer releases after checks",
            "honesty": "Demo seller with deterministic sample rows; no third-party "
                       "marketplace or revenue claim.",
        }


def make_handler(state: SellerState):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):  # quiet
            pass

        def _json(self, obj, status=200):
            body = json.dumps(obj).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            base = f"http://{self.headers.get('Host', '127.0.0.1')}"
            if self.path == "/.well-known/agent-payments.json":
                self._json(state.manifest(base))
            elif self.path == "/dataset/preview":
                d = state.dataset
                self._json({"schema": d["schema"], "generated_at": d["generated_at"],
                            "rows": d["rows"][:2], "total_rows": len(d["rows"])})
            elif self.path == "/dataset":
                self._json(state.dataset)
            elif self.path == "/health":
                self._json({"ok": True})
            else:
                self._json({"error": "not found"}, 404)

    return Handler


def serve(port: int = 8791, state: SellerState | None = None) -> ThreadingHTTPServer:
    server = ThreadingHTTPServer(("127.0.0.1", port), make_handler(state or SellerState()))
    return server


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8791)
    args = ap.parse_args()
    srv = serve(args.port)
    print(f"seller API on http://127.0.0.1:{args.port} "
          f"manifest: /.well-known/agent-payments.json")
    srv.serve_forever()
