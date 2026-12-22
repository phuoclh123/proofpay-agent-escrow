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
| 110-second P0 demo | https://youtu.be/k0vobu40kcU |
| Live judge UI | https://phuoclh123.github.io/proofpay-agent-escrow/ |
| Soroban contract | https://stellar.expert/explorer/testnet/contract/CAVNRSPDBVSQLVD5ER4DAZRFBCA7NMOHMGI7PD53SYXV2P6HX5WQZ5SH |
| Release path | Escrow #0: create → submit_proof → release, seller paid 10 XLM testnet |
| Refund path | Escrow #3: deadline passed → buyer refunded 1 XLM testnet (`ce1d7da0…bf02`) |
| Agent decision transcript | `python3 scripts/agent_trade.py` → `docs/agent-trade-transcript.json` |
| Judge Mode (browser) | Live UI button: disposable wallets + Friendbot → new escrow create/proof/release |
| Judge demo (1 command) | `make judge-demo` — fresh wallets, seller HTTP API, signed attestation, release escrow #6, refund escrow #7, SAC escrow #8 (`docs/judge-demo-transcript.json`) |
| DoraHacks submission | https://dorahacks.io/build/55930 (Under Review; organizer-private list) |
| Tests / reproduction | `cargo test` (17 tests) + `scripts/test_p0_offline.py` + CI + `scripts/verify_wasm.py` |
| v2 in-contract attestation | Contract `CBPEV5MNVE7MLBVXKFS2EI2WIJ7LZRPARUQFL5TGT4ZDKDBVKOQ54DXI`, escrow #0: release before attestation rejected, wrong signer rejected, attestation tx `a9d711009e2f…`, then released (`docs/attested-demo-transcript.json`, `scripts/attested_demo.py`) |
| Circle USDC settlement | v2 escrow #1: locked and released **1 Circle USDC** on Stellar testnet after in-contract attestation; create tx `05d12b7f…`, release tx `510df8e9…` (`docs/usdc-demo-transcript.json`, `scripts/usdc_demo.py --run`) |
| Market evidence | `docs/MARKET-EVIDENCE.md` — measured x402 demand vs ProofPay traction (zero, stated) |

## Problem → solution

Agents can already pay per request, but unconditional prepayment forces the
buyer to trust delivery, while post-payment forces the seller to trust the
buyer. ProofPay locks funds first, makes the acceptance commitment explicit,
then settles or refunds by contract rules.

## Verification has three layers — layers 1+3 enforced on-chain in v2

1. **Contract layer (implemented):** Soroban enforces buyer/seller roles,
   positive amount, deadline, status transitions and exact SHA-256 proof-hash
   equality. Wrong proof and double-spend are rejected.
2. **Buyer-policy layer (implemented as transparent script):**
   `scripts/agent_trade.py` scores competing offers by budget, schema,
   freshness, proof type and ETA; seller accepts only above its floor; buyer
   recomputes SHA-256 before release. These are deterministic policy agents,
   **not autonomous LLM agents**.
3. **External truth layer (signed attestation, in-contract in v2):**
   `scripts/verifier_attestation.py` checks schema/freshness/rows/sample and
   signs an Ed25519 attestation binding dataset hash + escrow terms. On the
   v2 contract (`CBPEV5MNVE7MLBVXKFS2EI2WIJ7LZRPARUQFL5TGT4ZDKDBVKOQ54DXI`,
   `deployment-v2.json`) `create_escrow_attested` stores the verifier key +
   terms hash and `submit_attestation` verifies the signature **inside
   Soroban** (`ed25519_verify`); release before attestation and wrong-signer
   signatures are rejected on-chain (escrow #0 transcript). Single verifier,
   not quorum. Dataset *truth* beyond those checks still needs sampling,
   quorum verifiers, reputation, or ZK — roadmap, not claimed. A matching
   hash alone proves commitment consistency, not dataset quality.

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
- Demo video (110s): https://youtu.be/k0vobu40kcU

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
cargo test                 # 17 tests: happy/refund, auth, replay, boundaries, isolation, in-contract attestation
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
Judges without author keys should use `make judge-demo` above, which creates
fresh Friendbot-funded wallets; `cargo test` + read-only verifier also need no keys.

## Honest scope / WIP

- v1 contract: hash commitment + buyer-policy attestation. v2 contract:
  attestation verified in-contract, release blocked until attested
  (single verifier, not quorum). ZK / quorum verifiers are roadmap.
- Assets proven: native XLM SAC, PPUSD test-asset SAC (judge-demo `--sac`;
  PPUSD is project-issued, not Circle USDC), and **Circle USDC on Stellar
  testnet**: v2 escrow #1 locked and released 1 USDC after proof +
  in-contract attestation (create `05d12b7f3e7c…`, attestation
  `89a1e03c3b77…`, release `510df8e9bae3…`; issuer
  `GBBD47IF6LWK7P7MDEVSCWR7DPUWV3NY3DTQEVFL4NAT4AQH3ZLLFLA5`, SAC
  `CBIELTK6YBZJU5UP2WWQEUCYKLPU6AUNZ2BQ4WWFEIE3USCIHMXQDAMA`).
  Full record: `docs/usdc-demo-transcript.json`; reproduce with
  `scripts/usdc_demo.py --run` after funding the buyer from Circle's
  testnet faucet (CAPTCHA web form, no public API for Stellar).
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
Hash commitment plus signed verifier attestation verified in-contract (v2)
are implemented; ZK proofs are roadmap, not claimed.

## Demo video

`demo-proofpay-p0.mp4` in this repository: a 110-second captioned walkthrough
of Judge Mode, dataset purchase, signed verifier, release, and refund branch.

## P0 upgrade (22/12/2026) — judge-transactable, observable, attestable

- **Judge Mode in the live UI:** disposable in-browser buyer/seller wallets,
  Friendbot funding, then a brand-new escrow on the deployed contract
  (create → submit_proof → release) with explorer links. Verified headlessly
  with the same Stellar JS SDK bundle (escrow #10 settled).
- **One-command judge demo:** `make judge-demo` (fresh wallets, no author
  keys). Buyer fetches the seller discovery manifest
  (`/.well-known/agent-payments.json`) and preview over real HTTP from
  `scripts/seller_api.py`, checks schema/freshness/price, locks funds
  committing to the manifest dataset hash, seller delivers the full dataset
  and submits proof, verifier signs an Ed25519 attestation, buyer verifies
  signature + hash, then releases. Refund branch and a non-native SAC escrow
  run in the same command. Latest run: release escrow #6
  (`612d22e9ac96b556…`), refund escrow #7
  (`5b36991030f87167…`), SAC escrow #8 in PPUSD test asset
  (`5caa3a159bb497b1…`). Full record: `docs/judge-demo-transcript.json`.
- **Minimal Python SDK:** `sdk/proofpay.py` — `create_escrow`,
  `submit_proof`, `release`, `refund`, `get_escrow`, Friendbot funding,
  trustline/payment and SAC deployment helpers; keys stay with the caller.
- **Hardening:** 17 contract unit tests, GitHub Actions CI (cargo test +
  WASM build + offline Python tests), `docs/THREAT-MODEL.md`, and
  `scripts/verify_wasm.py` (local build hash == deployment record == live
  contract instance WASM hash; upload tx successful on Horizon).

- **Circle USDC (22/12/2026):** v2 escrow #1 settled 1 Circle USDC on
  Stellar testnet — lock, proof, in-contract attestation, release
  (`docs/usdc-demo-transcript.json`).

Honesty unchanged: deterministic policy scripts, not autonomous LLM agents;
demo seller with sample rows; no user/revenue/traction claim; testnet only.
