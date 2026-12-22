# ProofPay threat model & limitations

Scope: Soroban escrow contract + buyer/seller/verifier policy scripts + judge UI.
Testnet only; no audit claim. Each row: attack → current defence → residual risk.

| # | Threat | Defence today | Residual / roadmap |
|---|---|---|---|
| 1 | Hash paradox: seller resubmits the known hash without delivering data | Buyer fetches dataset over HTTP, recomputes SHA-256, verifier attests schema/freshness/sample before release (judge-demo) | Dataset *truth/quality* still needs sampling, quorum verifiers, reputation or ZK. Single demo verifier can collude. |
| 2 | Buyer griefing: proof submitted, buyer never releases, refunds after deadline | Deadline is explicit in terms; seller sees it before delivering; refund path is symmetric and proven | No seller bond/compensation yet; seller's remedy is refusing future trades. Bond/slash is roadmap, not claimed. |
| 3 | Seller griefing: never delivers, buyer funds locked until deadline | Full refund after deadline (proven escrow #3 + judge-demo) | Capital lockup until deadline; choose short deadlines for small tasks. |
| 4 | Wrong-party calls (buyer submits proof, seller releases) | `require_auth` + stored buyer/seller equality; unit tests `only_seller_can_submit_proof`, `only_buyer_can_release_or_refund` | Key compromise of buyer/seller is out of contract scope. |
| 5 | Replay / double-spend: release twice, refund after release, resubmit proof | Status machine Funded→ProofSubmitted→Released\|Refunded; test `double_release_and_replay_rejected` | — |
| 6 | Invalid terms: zero/negative amount, past deadline | Contract guards + tests `invalid_amount_rejected`, `past_or_current_deadline_rejected`, exact-deadline boundary test | Buyer must still sanity-check seller/token addresses client-side (SDK does not allowlist). |
| 7 | Verifier attestation forgery/tampering | Ed25519 signature over canonical JSON binding dataset hash + escrow terms + checks; tamper tests in `scripts/test_p0_offline.py` | v1: buyer-policy only. v2: signature verified in-contract, release blocked until attested, replay bound to escrow id + terms hash. Verifier key rotation/quorum not implemented; single verifier can still collude. |
| 8 | Front-running proof submission | Proof hash is a commitment, not a secret; only stored seller can submit | Dataset itself may leak if delivered over plain HTTP in demo; production needs encrypted delivery. |
| 9 | Token risk: malicious/illiquid SAC, fee-on-transfer asset | Contract is token-agnostic; demo uses native XLM, PPUSD test SAC, and Circle USDC testnet (v2 escrow #1) | Buyer policy must allowlist token SACs (e.g. Circle USDC) before funding; not enforced on-chain. |
| 10 | Judge Mode disposable keys in browser | Keys generated in-page, testnet Friendbot funds only, never sent anywhere; warning shown in UI | Anyone with page access during session could extract keys — testnet only, tiny amounts, discard after use. Never reuse for mainnet. |
| 11 | RPC/Horizon lies or downtime | Explorer links + read-only verifier + WASM hash check (`scripts/verify_wasm.py`) | Single public RPC endpoint in SDK/UI; production should use multiple providers. |
| 12 | Wash reputation / fake traction | No reputation or traction claim is made | Seller score is roadmap; would need anti-wash design before claiming. |

## Explicit non-claims
- Not autonomous LLM agents: deterministic policy scripts with explicit rules.
- Circle USDC is proven on testnet only (v2 escrow #1, 1 USDC released
  after in-contract attestation); no mainnet USDC settlement is claimed.
  PPUSD in judge-demo remains a project-issued test asset, not Circle USDC.
- Not mainnet, not audited, no marketplace, no dispute arbitration.
