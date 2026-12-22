# Market evidence — demand for agent payments (not ProofPay traction)

Checked 22/12/2026. This page separates three things judges should not
confuse: (1) measured demand for agent *payments*, (2) Stellar shipping
that rail, (3) ProofPay's own traction — which is **zero users / zero
revenue today**, stated plainly. No number below is ProofPay's.

## Measured agent-payment demand (third-party, labelled)

- Coinbase (protocol operator, self-reported): x402 processed
  **230M+ transactions and $54M+ volume** in just over a year; Coinbase is
  the #1 facilitator with more than half of transactions.
  Source: https://www.coinbase.com/developer-platform/discover/launches/c4a-equities-x402
- Coinbase Agentic.Market launch (self-reported): **165M+ transactions,
  ~$50M+ volume, 480K+ agents** transacting; a public marketplace for
  discovering x402 services with live pricing/volume.
  Source: https://www.coinbase.com/developer-platform/discover/launches/agentic-market
- Exa.ai case study (Coinbase Business, vendor case study): **96K+ agent
  transactions, 700+ unique agents/wallets, 99.97% success** paying for
  data access via x402 — the same dataset/API procurement wedge ProofPay
  targets, except payment there is unconditional per request.
  Source: https://www.coinbase.com/business/real-results/case-studies/exa-ai
- Counterweight (independent analysis, 29/11/2026): screened x402 dollar
  volume is far smaller than raw counts — ~$15–26M screened, genuinely
  agent-driven spend estimated ~$5k–11k/month. Demand is real but early;
  headline forecasts ($190B–$5T by 2030) are assumptions, not evidence.
  Source: https://www.dpoch.dev/reports/agent-commerce-market-landscape

## Stellar specifically shipped this rail in 2026

- x402 and MPP are live on Stellar mainnet; Stellar docs (updated
  10/12/2026) document x402 with USDC default, testnet issuer
  `GBBD47IF6LWK7P7MDEVSCWR7DPUWV3NY3DTQEVFL4NAT4AQH3ZLLFLA5`, SEP-41
  contract `CBIELTK6YBZJU5UP2WWQEUCYKLPU6AUNZ2BQ4WWFEIE3USCIHMXQDAMA`.
  Sources: https://developers.stellar.org/docs/build/agentic-payments/x402
  and https://developers.stellar.org/meetings/2026/04/16

## The gap ProofPay fills

x402/MPP settle a request payment unconditionally: pay, then trust
delivery. For machine-verifiable work (dataset with committed hash +
schema/freshness checks), ProofPay adds the missing condition on the same
Stellar/USDC rail: funds lock first, release only after proof +
in-contract verifier attestation, refund after deadline. That is a
complement to x402, not a replacement claim.

## What would count as ProofPay demand evidence next

A named builder/marketplace running the SDK against a real seller API, or
verifiable builder feedback on the attested-escrow flow. Until then:
**no user, revenue, or willingness-to-pay claim is made.**
