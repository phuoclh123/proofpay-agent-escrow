#!/usr/bin/env python3
"""Transparent policy-agent dataset trade decision transcript.

This is NOT an autonomous LLM agent. It is deterministic buyer/seller policy
logic: the buyer scores competing dataset offers against budget, schema,
freshness, proof type and deadline; the seller accepts only above its floor;
the verifier checks schema + SHA-256 commitment before release is allowed.
The settlement records referenced are the real Stellar testnet escrows #0/#3.
"""
import hashlib, json

PROOF = "ProofPay demo proof: agent delivered dataset v1, sha256 committed"
OFFERS = [
    {"seller":"cheap-unverified","price_xlm":6,"schema":"csv-v0","freshness_h":72,"proof":"none","eta_min":5},
    {"seller":"dataset-v1-seller","price_xlm":10,"schema":"dataset-v1","freshness_h":2,"proof":"sha256-commitment","eta_min":15},
    {"seller":"premium-slow","price_xlm":14,"schema":"dataset-v1","freshness_h":1,"proof":"sha256-commitment","eta_min":180},
]
BUYER = {"budget_xlm":10,"required_schema":"dataset-v1","max_freshness_h":24,"required_proof":"sha256-commitment","max_eta_min":60}
SELLER_FLOOR_XLM = 9

def score(o):
    reasons=[]
    if o["price_xlm"]>BUYER["budget_xlm"]: reasons.append("over budget")
    if o["schema"]!=BUYER["required_schema"]: reasons.append("wrong schema")
    if o["freshness_h"]>BUYER["max_freshness_h"]: reasons.append("stale data")
    if o["proof"]!=BUYER["required_proof"]: reasons.append("no hash commitment")
    if o["eta_min"]>BUYER["max_eta_min"]: reasons.append("too slow")
    value = 100 - o["price_xlm"]*2 - o["freshness_h"] - o["eta_min"]/10
    return {"offer":o,"eligible":not reasons,"reject_reasons":reasons,"score":round(value,1)}

def main():
    scored=[score(o) for o in OFFERS]
    eligible=[s for s in scored if s["eligible"]]
    winner=max(eligible,key=lambda s:s["score"]) if eligible else None
    seller_accepts = bool(winner and winner["offer"]["price_xlm"]>=SELLER_FLOOR_XLM)
    digest=hashlib.sha256(PROOF.encode()).hexdigest()
    transcript={
      "honesty":"Deterministic policy agents with explicit rules; not autonomous LLM agents. Settlement txs are real Stellar testnet records.",
      "buyer_policy":BUYER,"seller_floor_xlm":SELLER_FLOOR_XLM,
      "offer_evaluation":scored,
      "decision":{"selected_seller":winner["offer"]["seller"] if winner else None,
                  "seller_accepts":seller_accepts,
                  "why":"Only offer inside budget with required schema, freshness, proof commitment and ETA."},
      "verification":{"layer_1_contract":"Soroban enforces amount, roles, deadline, status and exact proof-hash equality.",
                      "layer_2_buyer_policy":"Buyer checks schema/freshness/ETA before funding and recomputes SHA-256 before release.",
                      "layer_3_external":"Dataset quality/truth still needs signed verifier, sampling, reputation or ZK; not claimed.",
                      "proof_sha256":digest,
                      "matches_onchain_commitment":digest=="dfb6a6bb56501eb03c7389d74475c874f2197ee2882bb2503d07117efb5c45b8"},
      "settlement_evidence":{"release_escrow":0,"release_tx":"949143f60f18d2300393ea9d317f26f0bea02bc2982a12e82e990f5b5104f07e",
                             "refund_escrow":3,"refund_tx":"ce1d7da00d20e04c6bbaf0b621d7109429fba7740972cdbe4c4301a2df42bf02"}
    }
    print(json.dumps(transcript,indent=2))
    assert winner and seller_accepts and transcript["verification"]["matches_onchain_commitment"]

if __name__=="__main__": main()
