#!/usr/bin/env python3
"""Verify deployed WASM identity three ways:
 1. local build hash (target/wasm32v1-none/release/proofpay_escrow.wasm)
 2. deployment.json recorded wasm_hash + upload tx successful on Horizon
 3. live contract instance on Soroban RPC references that WASM hash
Exit 0 only if all available checks agree. Build first:
  cargo build --target wasm32v1-none --release -p proofpay-escrow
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
WASM = ROOT / "target/wasm32v1-none/release/proofpay_escrow.wasm"


def main():
    recorded = DEPLOYMENT["wasm_hash"]
    print(f"recorded wasm_hash: {recorded}")
    ok = True
    if WASM.exists():
        local = hashlib.sha256(WASM.read_bytes()).hexdigest()
        print(f"local build hash:   {local}  match={local == recorded}")
        ok &= local == recorded
    else:
        print("local WASM not built (cargo build --target wasm32v1-none --release)")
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
        resp = server.get_ledger_entries([key])
        entry_xdr = resp.entries[0].xdr
        live_match = recorded in entry_xdr.encode().hex() or bytes.fromhex(recorded) in bytes.fromhex(
            __import__("base64").b64decode(entry_xdr).hex())
        print(f"live contract instance references recorded WASM: {live_match}")
        ok &= bool(live_match)
    except Exception as e:  # RPC shape drift should be reported, not hidden
        print(f"live instance check unavailable: {type(e).__name__}: {e}")
        ok = False
    print("WASM VERIFY PASS" if ok else "WASM VERIFY INCOMPLETE/FAIL")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
