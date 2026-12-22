# DoraHacks Build 55930 — update text (paste into description, 22/12/2026)

Update 22/12: in-contract attestation (v2) is live on Stellar testnet.
Contract CBPEV5MNVE7MLBVXKFS2EI2WIJ7LZRPARUQFL5TGT4ZDKDBVKOQ54DXI
(create_escrow_attested / submit_attestation): the Soroban contract itself
verifies the verifier's Ed25519 signature over escrow id + terms hash and
blocks release until attested. Evidence escrow #0: release before
attestation rejected, wrong-signer signature rejected, attestation tx
a9d711009e2f9373a9c37865061baf296547e72e681b640cc60da086f8fb24e2, then
release tx 39d38339d50be1555ed6f984511c56bfb35e237cc950c9cc030f7f3e6902fa39.
Reproduce: scripts/attested_demo.py. 17 contract tests. Single verifier,
not quorum. Market evidence with sources and zero-traction disclosure:
docs/MARKET-EVIDENCE.md. Circle testnet USDC flow is scripted
(scripts/usdc_demo.py, trustlines done); only Circle's CAPTCHA faucet step
remains manual, so no USDC settlement is claimed yet.
