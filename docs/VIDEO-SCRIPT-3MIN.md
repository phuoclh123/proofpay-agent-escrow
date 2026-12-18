# ProofPay demo video — 3-minute script

Target: ≤3:00, screen recording + voiceover (English). Record at 1080p,
browser zoom 110%, terminal font ≥16px. No mainnet, testnet only.

## 0:00–0:25 — Problem
**Screen:** UI hero.
**Say:** "AI agents can pay for API calls with x402 — but that pays for a
request, not a result. If the seller agent never delivers, the money is
gone. ProofPay locks funds for a proven result, on Stellar."

## 0:25–0:55 — How it works
**Screen:** UI 4 steps (Lock → Prove → Release → Refund).
**Say:** "The buyer locks payment in a Soroban contract, committing to the
SHA-256 hash of the expected proof. The seller submits matching proof.
Only then can the buyer release. Miss the deadline, the buyer refunds in
full. The rules are enforced by code, not a platform."

## 0:55–1:40 — Live on testnet
**Screen:** UI escrow #0 card → click create_escrow tx → Stellar Expert.
**Say:** "This is real, on Stellar testnet. Escrow zero locked 10 XLM,
the seller submitted proof, and the contract released payment. Every step
is a transaction you can verify." (Show each tx briefly.)

## 1:40–2:15 — Verify it yourself
**Screen:** UI "Verify a proof yourself" → click Hash & compare → Match.
Then change one character → No match.
**Say:** "Anyone can verify: hash the proof document and compare with the
on-chain commitment. Change one character and the contract would reject
it with ProofMismatch."

## 2:15–2:45 — Run the code
**Screen:** terminal: `cargo test` (3 pass), then
`python scripts/verifier.py --escrow 0 --proof-text "…"`.
**Say:** "Clone the repo, run the tests, run the verifier against the live
contract — read-only, no keys needed. The e2e script repeats the full
happy path and refund path on testnet."

## 2:45–3:00 — Honest scope + close
**Screen:** UI footer / README honest-scope section.
**Say:** "Today verification is hash-commitment based; signed verifier
attestations and ZK proofs are the roadmap. ProofPay: don't pay for
promises — lock funds for proven results."

## Recording checklist
- [ ] UI open locally (`python3 -m http.server -d ui 8000`) or hosted link
- [ ] Stellar Expert contract + escrow #0 txs in tabs
- [ ] Terminal in repo root, venv active
- [ ] Mic test, notifications off
- [ ] Export MP4 ≤3:00, upload unlisted/public, link in DoraHacks form
