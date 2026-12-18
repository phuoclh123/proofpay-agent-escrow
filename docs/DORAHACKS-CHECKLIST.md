# Stellar Hacks: Full Orbit — submission checklist (checked 18/12/2026)

Source note: dorahacks.io rules page returned HTTP 405 to direct fetch on
18/12/2026; requirements below cross-checked from the event detail summary
and aggregators quoting it (MoonHub, DevHunt, Lumen Loop, DevGrantsDaily).
**Re-read the official rules page in a real browser before submitting.**

## Requirements vs ProofPay status
| Requirement | Status |
|---|---|
| Public open-source repo (GitHub/GitLab/Bitbucket) | ⏳ Le approved 18/12; public repo created, but Muse GitHub App not yet granted this repo: push_files tree creation returned 403 Resource not accessible by integration. Select proofpay-agent-escrow for Muse GitHub App, then push 25-file secret-clean snapshot |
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
1. ⏳ Chọn proofpay-agent-escrow cho Muse GitHub App tại https://github.com/apps/meta-muse-ai/installations/new (Only select repositories → proofpay-agent-escrow → Save), rồi push snapshot + Pages workflow đã sẵn. Repo hiện chỉ có initial empty README commit 31f2ad2.
2. Quay video demo ≤3 phút theo kịch bản, upload, lấy link.
3. Đọc rules chính thức trên trình duyệt thật, xác nhận eligibility/KYC.
4. Đăng ký DoraHacks + nộp form (Le duyệt nội dung trước khi submit).
5. ⏳ UI public GitHub Pages qua workflow .github/workflows/pages.yml sau khi push.
6. (Optional) Escrow demo bằng USDC test asset nếu còn thời gian.
