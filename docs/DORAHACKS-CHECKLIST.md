# Stellar Hacks: Full Orbit — submission checklist (checked 18/12/2026)

Source note: dorahacks.io rules page returned HTTP 405 to direct fetch on
18/12/2026; requirements below cross-checked from the event detail summary
and aggregators quoting it (MoonHub, DevHunt, Lumen Loop, DevGrantsDaily).
**Re-read the official rules page in a real browser before submitting.**

## Requirements vs ProofPay status
| Requirement | Status |
|---|---|
| Public open-source repo (GitHub/GitLab/Bitbucket) | ✅ https://github.com/phuoclh123/proofpay-agent-escrow — 24/25 file đã push; file workflow Pages không ghi được bằng quyền integration, thay bằng Pages branch deploy |
| Demo UI public | ✅ https://phuoclh123.github.io/proofpay-agent-escrow/ — kiểm chứng live 23:30 VN 18/12/2026 (fetch trả đủ trang ProofPay, contract ID, escrow #0 Released / #1 Funded) sau khi Le Save Pages main/(root) |
| Clear README: what/who/how to run, honest WIP | ✅ README.md |
| Runs on Stellar testnet/mainnet | ✅ Soroban contract live on testnet |
| Contract IDs / tx hashes for judges | ✅ deployment.json + README + UI |
| Clear run instructions, one demo command | ✅ cargo test / verifier / e2e / UI server |
| Only work done during hackathon scored | ✅ Built 18/12, submissions open 14/12 |
| Demo video optional | ⚠️ Script ready (docs/VIDEO-SCRIPT-3MIN.md), chưa quay |
| Deadline 29/12/2026 20:00 UTC = 03:00 30/12 VN | 🎯 Submit early 27/12 |

## Prizes / judging
- $10,000 paid in XLM, top 10: 3,000 / 2,000 / 1,250 / 1,000 / 750 / 400×5.
- Judging: Working product 30, Innovation 25, Market fit 25, Code quality 20.
- Judges clone and run; unconfirmed claims count as not done.

## Winner obligations (aggregator summary — verify in official rules)
- Payee passes ID + selfie check via Didit.
- W-9 (US) or W-8BEN (non-US) tax form within 14 days.
- One prize per project; XLM at market rate on payment day.
- If fewer than 10 eligible projects, remaining prizes not awarded.

## Còn thiếu trước 27/12
1. ✅ Repo public đã push 24/25 file; Le đã Save GitHub Pages main/(root) tối 18/12/2026.
2. ✅ Demo https://phuoclh123.github.io/proofpay-agent-escrow/ đã live, kiểm chứng 23:30 VN 18/12/2026.
3. ✅ Video P0 110s: https://youtu.be/k0vobu40kcU
4. ✅ Rules/eligibility đối chiếu; thắng mới Didit KYC + W-8BEN.
5. ✅ Đã nộp 22/12/2026: https://dorahacks.io/build/55930 — Under Review, organizer-private.
6. ✅ Circle USDC testnet: v2 escrow #1 lock/release 1 USDC sau attestation in-contract (`docs/usdc-demo-transcript.json`); PPUSD chỉ là test asset phụ trong judge-demo.
