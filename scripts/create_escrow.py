#!/usr/bin/env python3
import hashlib, json, re, time
from pathlib import Path
import requests
from stellar_sdk import Asset, Keypair, Network, SorobanServer, TransactionBuilder, scval
from stellar_sdk import xdr as X

ROOT = Path(__file__).resolve().parent.parent
CONTRACT = "CAVNRSPDBVSQLVD5ER4DAZRFBCA7NMOHMGI7PD53SYXV2P6HX5WQZ5SH"
DEPLOY_TX = "964e642c260bd7074aa8aad5bd61383bdae3e3fb9c2afafe510e07435e88edbd"
PASSPHRASE = Network.TESTNET_NETWORK_PASSPHRASE

def load(alias):
    text = (Path.home() / f".config/stellar/identity/{alias}.toml").read_text()
    return Keypair.from_mnemonic_phrase(re.search(r'seed_phrase\s*=\s*"([^"]+)"', text).group(1))

buyer, seller = load("proofpay-deployer"), load("proofpay-seller")
server = SorobanServer("https://soroban-testnet.stellar.org")
native_sac = Asset.native().contract_id(PASSPHRASE)
proof_hash = hashlib.sha256(b"ProofPay demo proof: agent delivered dataset v1, sha256 committed").digest()
deadline = int(time.time()) + 7 * 24 * 3600
amount = 100_000_000

acct = server.load_account(buyer.public_key)
tx = (TransactionBuilder(acct, PASSPHRASE, base_fee=100_000)
      .append_invoke_contract_function_op(CONTRACT, "create_escrow", [
          scval.to_address(buyer.public_key), scval.to_address(seller.public_key),
          scval.to_address(native_sac), scval.to_int128(amount),
          scval.to_bytes(proof_hash), scval.to_uint64(deadline)])
      .set_timeout(180).build())
tx = server.prepare_transaction(tx)
tx.sign(buyer)
resp = server.send_transaction(tx)
print("create_escrow submitted", resp.hash, resp.status)
for _ in range(90):
    r = requests.get(f"https://horizon-testnet.stellar.org/transactions/{resp.hash}", timeout=20)
    if r.status_code == 200:
        d = r.json(); print("horizon successful", d["successful"], "ledger", d["ledger"])
        assert d["successful"]
        break
    time.sleep(3)
else:
    raise SystemExit("timeout")

# verify escrow_count and get_escrow(0) via simulation
for fn, args in [("escrow_count", []), ("get_escrow", [scval.to_uint64(0)])]:
    acct = server.load_account(buyer.public_key)
    tx = (TransactionBuilder(acct, PASSPHRASE, base_fee=100_000)
          .append_invoke_contract_function_op(CONTRACT, fn, args).set_timeout(60).build())
    sim = server.simulate_transaction(tx)
    print(fn, "error=", sim.error, "result_xdr=", sim.results[0].xdr if sim.results else None)

out = {
    "network": "testnet", "buyer": buyer.public_key, "seller": seller.public_key,
    "contract_id": CONTRACT,
    "wasm_hash": "3f637ec55093d474b63e9cb7d28ee60d2241770927f8c2842f29a14948f60fd5",
    "upload_tx": "c6026998f8d7a03c1cd9173d272e52ba2b559d675623163cb27b89f7cc91bf6b",
    "deploy_tx": DEPLOY_TX, "create_escrow_tx": resp.hash, "escrow_id": 0,
    "amount_stroops": amount, "amount_xlm_testnet": 10,
    "proof_hash_hex": proof_hash.hex(), "deadline_unix": deadline,
    "native_sac": native_sac,
    "explorer_contract": f"https://stellar.expert/explorer/testnet/contract/{CONTRACT}",
    "explorer_create_escrow_tx": f"https://stellar.expert/explorer/testnet/tx/{resp.hash}",
    "explorer_deploy_tx": f"https://stellar.expert/explorer/testnet/tx/{DEPLOY_TX}",
}
(ROOT / "deployment.json").write_text(json.dumps(out, indent=2))
print(json.dumps(out, indent=2))
