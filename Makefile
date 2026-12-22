PY := .venv/bin/python

setup:
	python3 -m venv .venv && .venv/bin/pip install stellar-sdk requests

judge-demo: ## one command, fresh wallets, release + refund on testnet
	$(PY) scripts/judge_demo.py --sac

test: ## contract unit tests + offline P0 tests
	cargo test
	$(PY) scripts/test_p0_offline.py

verify-live: ## read-only checks against deployed contract + WASM identity
	$(PY) scripts/verifier.py --escrow 0 --proof-text "ProofPay demo proof: agent delivered dataset v1, sha256 committed"
	$(PY) scripts/verify_wasm.py

seller-api:
	$(PY) scripts/seller_api.py --port 8791
