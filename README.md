# ProofPay Agent Escrow

**x402 pays for a request. ProofPay locks funds for a proven result.**

ProofPay is a proof-gated escrow for AI-agent commerce on Stellar (Soroban):
a buyer agent locks payment in a smart contract, committing to the SHA-256
hash of the expected proof/terms. The seller agent submits proof matching
that commitment; only then can the buyer release funds. If the deadline
passes without release, the buyer refunds in full. No pay-first risk, no
manual marketplace dispute for machine-verifiable work.

## Verify in 60 seconds — evidence first

| Evidence | Link / result |
|---|---|
| 90-second demo | https://youtu.be/axwRrUzvRS4 |
| Live judge UI | https://phuoclh123.github.io/proofpay-agent-escrow/ |
| Soroban contract | https://stellar.expert/explorer/testnet/contract/CAVNRSPDBVSQLVD5ER4DAZRFBCA7NMOHMGI7PD53SYXV2P6HX5WQZ5SH |
| Release path | Escrow #0: create → submit_proof → release, seller paid 10 XLM testnet |
| Refund path | Escrow #3: deadline passed → buyer refunded 1 XLM testnet (`ce1d7da0…bf02`) |
| Agent decision transcript | `python3 scripts/agent_trade.py` → `docs/agent-trade-transcript.json` |
| Tests / reproduction | `cargo test` (3 tests) + read-only `scripts/verifier.py` + `scripts/e2e_testnet.py` |

## Problem → solution

Agents can already pay per request, but unconditional prepayment forces the
buyer to trust delivery, while post-payment forces the seller to trust the
buyer. ProofPay locks funds first, makes the acceptance commitment explicit,
then settles or refunds by contract rules.

## Verification has three layers — only layer 1 is on-chain today

1. **Contract layer (implemented):** Soroban enforces buyer/seller roles,
   positive amount, deadline, status transitions and exact SHA-256 proof-hash
   equality. Wrong proof and double-spend are rejected.
2. **Buyer-policy layer (implemented as transparent script):**
   `scripts/agent_trade.py` scores competing offers by budget, schema,
   freshness, proof type and ETA; seller accepts only above its floor; buyer
   recomputes SHA-256 before release. These are deterministic policy agents,
   **not autonomous LLM agents**.
3. **External truth layer (roadmap, not claimed):** whether a dataset is
   accurate/valuable still needs sampling, signed verifier attestations,
   reputation, or ZK. A matching hash proves commitment consistency, not
   dataset quality by itself.

## First market scenario (illustrative, not revenue evidence)

A research agent needs a fresh `dataset-v1` feed within 60 minutes and has a
10-unit budget. Today it either prepays an unknown seller, waits for manual
procurement/dispute handling, or skips the purchase. With ProofPay it compares
offers, rejects stale/wrong-schema/no-proof offers, locks funds only for the
eligible seller, verifies the commitment, then releases; if delivery never
arrives, the refund branch returns funds. The economic value is avoiding
unconditional prepayment and manual dispute work on machine-verifiable tasks.
No user, revenue, or willingness-to-pay claim is made yet.

## Links

- Repository: https://github.com/phuoclh123/proofpay-agent-escrow
- Live judge UI: https://phuoclh123.github.io/proofpay-agent-escrow/
- Demo video (90s): https://youtu.be/axwRrUzvRS4

## Live on Stellar testnet (verified 18/12/2026)

- Contract: `CAVNRSPDBVSQLVD5ER4DAZRFBCA7NMOHMGI7PD53SYXV2P6HX5WQZ5SH`
  https://stellar.expert/explorer/testnet/contract/CAVNRSPDBVSQLVD5ER4DAZRFBCA7NMOHMGI7PD53SYXV2P6HX5WQZ5SH
- Upload WASM tx: `c6026998f8d7a03c1cd9173d272e52ba2b559d675623163cb27b89f7cc91bf6b`
- Deploy tx: `964e642c260bd7074aa8aad5bd61383bdae3e3fb9c2afafe510e07435e88edbd`
- Escrow #0 create (locks 10 XLM testnet): `140aa6e7316313fa5d7d59f8c89b8ea100fee405b3cea5f06b5484094dd6b263`
- Escrow #0 submit_proof: `1f82603929c606c04bd2489e62d6f669115e89ac88a5351481ff52ebf1b94a8d`
- Escrow #0 release (seller +10 XLM): `949143f60f18d2300393ea9d317f26f0bea02bc2982a12e82e990f5b5104f07e`
- Escrow #1 create (Funded demo state): `714e2e77df3711a0c6b28784b61c5de715eeb689c75a4ef5cb8ad17ccac5a1f7`

Full machine-readable record: `deployment.json`.

## Contract API

| Function | Caller | Effect |
|---|---|---|
| `create_escrow(buyer, seller, token, amount, proof_hash, deadline) -> id` | buyer | Locks `amount` of `token` (any SAC, demo uses native XLM SAC) in the contract |
| `submit_proof(seller, id, proof_hash)` | seller | Marks proof submitted; hash must equal the commitment |
| `release(buyer, id)` | buyer | Pays seller; requires proof submitted |
| `refund(buyer, id)` | buyer | Full refund after deadline if not released |
| `get_escrow(id)` / `escrow_count()` | anyone | Read state |

Guards: positive amount, future deadline, role checks, status machine
(Funded → ProofSubmitted → Released | Refunded), double-spend impossible,
wrong proof rejected. Covered by unit tests.

## Clone and run

Prerequisites: Rust stable + `wasm32v1-none` target, Stellar CLI 30.x
(or Python 3.12 + `stellar-sdk` for the deploy scripts).

```bash
rustup target add wasm32v1-none
cargo test                 # 3 tests: happy path, refund, rejection guards
stellar contract build     # -> target/wasm32v1-none/release/proofpay_escrow.wasm
```

Deploy to testnet (standard network, Stellar CLI):

```bash
stellar keys generate deployer --network testnet --fund
stellar contract deploy \
  --wasm target/wasm32v1-none/release/proofpay_escrow.wasm \
  --source deployer --network testnet
```

Note: on the author's build machine the Rust CLI could not traverse the
egress proxy, so deployment used the equivalent Python scripts in
`scripts/` (`deploy_v2.py`, `create_escrow.py`) against the same testnet
RPC. The contract and transactions are identical either way.

## Verify the live contract (read-only, no keys)

```bash
python3 -m venv .venv && .venv/bin/pip install stellar-sdk requests
.venv/bin/python scripts/verifier.py --escrow 0 \
  --proof-text "ProofPay demo proof: agent delivered dataset v1, sha256 committed"
# -> proof_matches_commitment: true, status Released, exit code 0
.venv/bin/python scripts/verifier.py --escrow 1   # funded demo escrow
```

## Judge UI

Live: https://phuoclh123.github.io/proofpay-agent-escrow/

Or locally:

```bash
python3 -m http.server -d ui 8000   # open http://localhost:8000
```

Shows the live contract, escrow #0/#1 with explorer links and Horizon tx
status, and a local SHA-256 proof checker against the on-chain commitment.

## End-to-end test on testnet

```bash
.venv/bin/python scripts/e2e_testnet.py
```

Creates two fresh 1 XLM testnet escrows on the deployed contract and runs
both paths with assertions: create → submit_proof → release, and
create → wait past deadline → refund. Results land in `e2e-results.json`.
Requires the author's testnet identities; judges without keys can rely on
`cargo test` + the read-only verifier + explorer links above.

## Honest scope / WIP

- Proof verification is hash-commitment based: the contract enforces that
  submitted proof matches the hash committed at funding time. Richer
  verifier attestations (signed verifier, ZK) are roadmap, not claimed.
- Demo asset is testnet XLM via the native Stellar Asset Contract; any SAC
  token (e.g. USDC) works through the same `token` parameter.
- No marketplace, dispute arbitration, or mainnet deployment yet.

## Why Stellar

Sub-cent fees and ~5s finality make per-task agent escrow economical;
Soroban enforces the release/refund rules in code instead of trusting a
platform; SAC gives native access to XLM and issued stablecoins.

## Observable trade: Buyer Agent buys a dataset

The judge UI now replays one complete, observable trade in 30–60 seconds:
Buyer Agent locks **10 XLM testnet** for dataset v1 → Seller Agent submits the
agreed proof → the judge recomputes SHA-256 locally against the on-chain
commitment → Buyer releases → Seller is paid. The alternative branch is also
shown: escrow #3 deadline passed without release and the buyer refunded in
full (`ce1d7da00d20e04c6bbaf0b621d7109429fba7740972cdbe4c4301a2df42bf02`).

Honesty note: buyer/seller roles in this replay were scripted testnet wallets,
not autonomous AI agents. The settlement transactions are real Stellar testnet
transactions; the replay is an interactive presentation of those records.

## Who is ProofPay for? (market fit)

ProofPay is built for AI agents that purchase machine-verifiable services from
other agents. The first wedge is **dataset procurement**: a buyer agent locks
payment on Stellar, a seller delivers the agreed result, and settlement follows
the escrow conditions. Buyers avoid unconditional upfront payments; sellers see
a funded commitment before delivering work; agent marketplaces can embed
conditional settlement without manual disputes for verifiable tasks.

x402-style payment lets agents pay per request. ProofPay adds the missing
condition: **pay for a proven result, refund if it never arrives.**
Hash-commitment verification is the first primitive; signed verifier
attestations and ZK proofs are roadmap, not claimed.

## Demo video

`demo-proofpay-90s.mp4` in this repository: a 90-second captioned walkthrough
of the dataset purchase, proof verification, release, and refund branch.
