# Stellar spike ProofPay — báo cáo 18/12/2026

## Verdict: PASS điều kiện dừng cứng
Deploy Soroban thật + create_escrow khóa 10 XLM testnet + submit_proof +
release đều thành công on-chain trong khoảng 18 phút thực tế
(22:10–22:28 VN), dưới trần spike 4 giờ. Không mock, không mainnet,
không tiền thật, chưa đăng ký/nộp DoraHacks.

## Bằng chứng testnet
- Contract: CAVNRSPDBVSQLVD5ER4DAZRFBCA7NMOHMGI7PD53SYXV2P6HX5WQZ5SH
- Explorer: https://stellar.expert/explorer/testnet/contract/CAVNRSPDBVSQLVD5ER4DAZRFBCA7NMOHMGI7PD53SYXV2P6HX5WQZ5SH
- Upload tx c6026998...bf6b, deploy tx 964e642c...edbd
- Escrow #0 create 140aa6e7...263 (10 XLM locked, status Funded đọc lại qua get_escrow)
- submit_proof 1f826039...a8d, release 949143f6...f07e
  (seller 10.000 -> 10.009,9991015 XLM testnet sau phí)
- Escrow #1 create 714e2e77...a1f7 (Funded, demo state), escrow_count=2
- Chi tiết: deployment.json

## Test local
cargo test: 3/3 PASS (happy path fund→proof→release, refund sau deadline,
wrong proof/early release/double-spend bị chặn). Wasm 6.691 bytes,
hash 3f637ec5...fd5, 6 hàm export.

## Ví phụ
- Buyer/deployer GCOOTF4EDDX5YAOOK5RJ3VRXPUVYSLQMAAAFIDXBB5K7VMOPYOCZKJ3W
- Seller GDFRYI6Z7ONPMNHYVFOWOG3BF6UQFMB5WK5D5CJTSNVZ7AOIZS5ZQH3I
- Khóa seed phrase trong ~/.config/stellar/identity/*.toml (600, thư mục 700),
  đã đăng ký wallet-registry.md, fund Friendbot 10.000 XLM testnet/ví.
  Không lộ secret trong báo cáo/repo.

## Blocker đã gặp và cách xử lý
Stellar CLI 30.1.0 không qua được egress proxy của máy (client error
Connect), RPC getTransaction poll chậm/timeout. Xử lý: deploy bằng
Python stellar-sdk 17.0.2 qua proxy + poll Horizon REST. Contract/tx
giống hệt đường CLI. README ghi rõ điều này cho giám khảo.

## Còn thiếu để nộp 27/12
1. Verifier script + UI đọc trạng thái tối thiểu (create/submit/release/refund).
2. README hoàn thiện + ảnh chụp demo, video 3 phút (optional nhưng nên có).
3. Repo GitHub public (chưa push, chờ Le duyệt), kiểm tra rules DoraHacks trực tiếp.
4. Cân nhắc escrow USDC test asset, event chuẩn #[contractevent] thay publish deprecated.
5. Lịch: 20/12 e2e/UI, 21/12 đệm, 23–26/12 đóng băng, 27/12 nộp sớm.
