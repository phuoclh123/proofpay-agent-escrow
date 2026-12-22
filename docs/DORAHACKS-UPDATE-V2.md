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
docs/MARKET-EVIDENCE.md. Circle USDC settlement is now proven on Stellar
testnet: v2 escrow #1 locked and released 1 Circle USDC after proof +
in-contract attestation (create tx
05d12b7f3e7c73c4e634e014c7d64446c4cb76129c7dbbc31879713a5c27be65,
attestation tx
89a1e03c3b77ab3c117e829dda061c015ece3fd04affa192fc57197382b15543,
release tx
510df8e9bae3c6f968504596ac8e082b9a14d0b0ac86e99678993099612ffcec).
Issuer GBBD47IF6LWK7P7MDEVSCWR7DPUWV3NY3DTQEVFL4NAT4AQH3ZLLFLA5, SAC
CBIELTK6YBZJU5UP2WWQEUCYKLPU6AUNZ2BQ4WWFEIE3USCIHMXQDAMA. Transcript:
docs/usdc-demo-transcript.json; reproduce: scripts/usdc_demo.py --run
(buyer funded from Circle's testnet faucet).
