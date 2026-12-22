#!/usr/bin/env python3
"""Verify deployed WASM identity for both contracts:
 v1 (deployment.json, submitted build): recorded hash + upload tx + live
    instance references it. Local source is now v2, so local != v1 by design.
 v2 (deployment-v2.json, attested): local build hash == recorded == live
    instance reference.
Exit 0 only if all checks agree. Build first: stellar contract build
"""
import hashlib
import json
import sys
from pathlib import Path

import requests
from stellar_sdk import Address, SorobanServer
from stellar_sdk.xdr import (ContractDataDurability, LedgerEntryType, LedgerKey,
                             LedgerKeyContractData, SCVal, SCValType)

ROOT = Path(__file__).resolve().parent.parent
DEPLOYMENT = json.loads((ROOT / "deployment.json").read_text())
DEPLOYMENT_V2 = json.loads((ROOT / "deployment-v2.json").read_text())
WASM = ROOT / "target/wasm32v1-none/release/proofpay_escrow.wasm"


def main():
    recorded = DEPLOYMENT["wasm_hash"]
    print(f"recorded wasm_hash: {recorded}")
    ok = True
    if WASM.exists():
        local = hashlib.sha256(WASM.read_bytes()).hexdigest()
        print(f"local build hash:   {local}")
        print(f"local == v2 recorded: {local == DEPLOYMENT_V2['wasm_hash']}")
        ok &= local == DEPLOYMENT_V2["wasm_hash"]
    else:
        print("local WASM not built (stellar contract build)")
        ok = False
    r = requests.get(
        f"https://horizon-testnet.stellar.org/transactions/{DEPLOYMENT['upload_tx']}",
        timeout=20)
    upload_ok = r.status_code == 200 and r.json().get("successful") is True
    print(f"upload tx on Horizon successful: {upload_ok} ({DEPLOYMENT['upload_tx'][:16]}…)")
    ok &= upload_ok
    # Live instance -> executable WASM hash via RPC ledger entry.
    try:
        server = SorobanServer("https://soroban-testnet.stellar.org")
        key = LedgerKey(
            type=LedgerEntryType.CONTRACT_DATA,
            contract_data=LedgerKeyContractData(
                contract=Address(DEPLOYMENT["contract_id"]).to_xdr_sc_address(),
                key=SCVal(type=SCValType.SCV_LEDGER_KEY_CONTRACT_INSTANCE),
                durability=ContractDataDurability.PERSISTENT,
            ),
        )
        import base64
        for label, dep in (("v1", DEPLOYMENT), ("v2", DEPLOYMENT_V2)):
            k = LedgerKey(
                type=LedgerEntryType.CONTRACT_DATA,
                contract_data=LedgerKeyContractData(
                    contract=Address(dep["contract_id"]).to_xdr_sc_address(),
                    key=SCVal(type=SCValType.SCV_LEDGER_KEY_CONTRACT_INSTANCE),
                    durability=ContractDataDurability.PERSISTENT,
                ),
            )
            resp = server.get_ledger_entries([k])
            raw = base64.b64decode(resp.entries[0].xdr)
            live_match = bytes.fromhex(dep["wasm_hash"]) in raw
            print(f"live {label} instance references recorded WASM: {live_match}")
            ok &= bool(live_match)
    except Exception as e:  # RPC shape drift should be reported, not hidden
        print(f"live instance check unavailable: {type(e).__name__}: {e}")
        ok = False
    print("WASM VERIFY PASS" if ok else "WASM VERIFY INCOMPLETE/FAIL")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
