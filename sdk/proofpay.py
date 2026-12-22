#!/usr/bin/env python3
"""ProofPay minimal Python SDK (Stellar testnet).

Five-line integration:
    from sdk.proofpay import ProofPayClient, fund_friendbot
    from stellar_sdk import Keypair
    buyer, seller = Keypair.random(), Keypair.random()
    fund_friendbot(buyer); fund_friendbot(seller)
    client = ProofPayClient()  # deployed testnet contract by default
    escrow_id, tx = client.create_escrow(buyer, seller.public_key, amount_stroops=10_000_000,
                                         proof_text="dataset v1 delivered", deadline_unix=...)

The contract is token-agnostic: pass ``token_sac`` = SAC contract id of any
Stellar asset (native XLM by default; USDC/PPUSD/etc. via ``asset_sac_id``).
Keys stay with the caller; this SDK never stores secrets.
"""
import hashlib
import time

import requests
from stellar_sdk import Asset, Keypair, Network, SorobanServer, TransactionBuilder, scval

CONTRACT_ID = "CAVNRSPDBVSQLVD5ER4DAZRFBCA7NMOHMGI7PD53SYXV2P6HX5WQZ5SH"
RPC_URL = "https://soroban-testnet.stellar.org"
HORIZON_URL = "https://horizon-testnet.stellar.org"
FRIENDBOT_URL = "https://friendbot.stellar.org"
PASSPHRASE = Network.TESTNET_NETWORK_PASSPHRASE


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def proof_hash(proof_text: str) -> bytes:
    return hashlib.sha256(proof_text.encode()).digest()


def asset_sac_id(code: str, issuer: str) -> str:
    """SAC contract id for a classic asset, e.g. asset_sac_id('USDC', issuer)."""
    return Asset(code, issuer).contract_id(PASSPHRASE)


def native_sac_id() -> str:
    return Asset.native().contract_id(PASSPHRASE)


def fund_friendbot(keypair: Keypair, timeout: int = 60) -> str:
    """Fund a fresh testnet account via Friendbot. Returns public key."""
    r = requests.get(FRIENDBOT_URL, params={"addr": keypair.public_key}, timeout=timeout)
    if r.status_code not in (200, 400):  # 400 = already funded
        r.raise_for_status()
    return keypair.public_key


class ProofPayClient:
    def __init__(self, contract_id: str = CONTRACT_ID, rpc_url: str = RPC_URL):
        self.contract_id = contract_id
        self.server = SorobanServer(rpc_url)

    # -- low level ---------------------------------------------------------
    def _invoke(self, signer: Keypair, fn: str, args: list) -> str:
        acct = self.server.load_account(signer.public_key)
        tx = (
            TransactionBuilder(acct, PASSPHRASE, base_fee=100_000)
            .append_invoke_contract_function_op(self.contract_id, fn, args)
            .set_timeout(180)
            .build()
        )
        tx = self.server.prepare_transaction(tx)
        tx.sign(signer)
        resp = self.server.send_transaction(tx)
        if resp.status == "ERROR":
            raise RuntimeError(f"{fn} rejected: {resp.error_result_xdr}")
        for _ in range(60):
            r = requests.get(f"{HORIZON_URL}/transactions/{resp.hash}", timeout=20)
            if r.status_code == 200:
                if not r.json()["successful"]:
                    raise RuntimeError(f"{fn} tx failed on-chain: {resp.hash}")
                return resp.hash
            time.sleep(3)
        raise TimeoutError(f"timeout waiting for {fn} {resp.hash}")

    def _simulate(self, source_public: str, fn: str, args: list):
        acct = self.server.load_account(source_public)
        tx = (
            TransactionBuilder(acct, PASSPHRASE, base_fee=100_000)
            .append_invoke_contract_function_op(self.contract_id, fn, args)
            .set_timeout(60)
            .build()
        )
        sim = self.server.simulate_transaction(tx)
        if sim.error:
            raise RuntimeError(f"simulate {fn}: {sim.error}")
        return scval.to_native(sim.results[0].xdr)

    # -- escrow lifecycle --------------------------------------------------
    def create_escrow(self, buyer: Keypair, seller_public: str, amount_stroops: int,
                      proof_digest: bytes, deadline_unix: int,
                      token_sac: str | None = None) -> tuple[int, str]:
        """Lock funds; returns (escrow_id, create_tx_hash)."""
        tx = self._invoke(buyer, "create_escrow", [
            scval.to_address(buyer.public_key),
            scval.to_address(seller_public),
            scval.to_address(token_sac or native_sac_id()),
            scval.to_int128(amount_stroops),
            scval.to_bytes(proof_digest),
            scval.to_uint64(deadline_unix),
        ])
        return self.escrow_count(buyer.public_key) - 1, tx

    def create_escrow_attested(self, buyer: Keypair, seller_public: str,
                               amount_stroops: int, proof_digest: bytes,
                               deadline_unix: int, verifier_public: str,
                               terms_digest: bytes,
                               token_sac: str | None = None) -> tuple[int, str]:
        """v2: release also requires in-contract Ed25519 attestation."""
        from stellar_sdk import StrKey
        tx = self._invoke(buyer, "create_escrow_attested", [
            scval.to_address(buyer.public_key),
            scval.to_address(seller_public),
            scval.to_address(token_sac or native_sac_id()),
            scval.to_int128(amount_stroops),
            scval.to_bytes(proof_digest),
            scval.to_uint64(deadline_unix),
            scval.to_bytes(StrKey.decode_ed25519_public_key(verifier_public)),
            scval.to_bytes(terms_digest),
        ])
        return self.escrow_count(buyer.public_key) - 1, tx

    def submit_attestation(self, relayer: Keypair, escrow_id: int,
                           signature: bytes) -> str:
        return self._invoke(relayer, "submit_attestation", [
            scval.to_uint64(escrow_id), scval.to_bytes(signature)])

    def submit_proof(self, seller: Keypair, escrow_id: int, proof_digest: bytes) -> str:
        return self._invoke(seller, "submit_proof", [
            scval.to_address(seller.public_key),
            scval.to_uint64(escrow_id),
            scval.to_bytes(proof_digest),
        ])

    def release(self, buyer: Keypair, escrow_id: int) -> str:
        return self._invoke(buyer, "release", [
            scval.to_address(buyer.public_key), scval.to_uint64(escrow_id)])

    def refund(self, buyer: Keypair, escrow_id: int) -> str:
        return self._invoke(buyer, "refund", [
            scval.to_address(buyer.public_key), scval.to_uint64(escrow_id)])

    def escrow_count(self, source_public: str) -> int:
        return int(self._simulate(source_public, "escrow_count", []))

    def get_escrow(self, source_public: str, escrow_id: int) -> dict:
        raw = self._simulate(source_public, "get_escrow", [scval.to_uint64(escrow_id)])
        status = raw["status"]
        raw["status"] = status[0] if isinstance(status, (list, tuple)) else str(status)
        if isinstance(raw.get("proof_hash"), (bytes, bytearray)):
            raw["proof_hash"] = bytes(raw["proof_hash"]).hex()
        return raw

    def deploy_sac(self, deployer: Keypair, code: str, issuer: str) -> str:
        """Deploy the Stellar Asset Contract for a classic asset if needed.

        Native XLM and Circle USDC SACs already exist; a freshly issued test
        asset needs its SAC deployed before escrow transfers can touch it.
        """
        acct = self.server.load_account(deployer.public_key)
        tx = (TransactionBuilder(acct, PASSPHRASE, base_fee=100_000)
              .append_create_stellar_asset_contract_from_asset_op(Asset(code, issuer))
              .set_timeout(180).build())
        tx = self.server.prepare_transaction(tx)
        tx.sign(deployer)
        return self._submit_classic(tx)

    # -- classic-asset helpers (for SAC escrows such as USDC) --------------
    def add_trustline(self, holder: Keypair, code: str, issuer: str) -> str:
        acct = self.server.load_account(holder.public_key)
        tx = (TransactionBuilder(acct, PASSPHRASE, base_fee=100_000)
              .append_change_trust_op(Asset(code, issuer))
              .set_timeout(180).build())
        tx.sign(holder)
        return self._submit_classic(tx)

    def pay_asset(self, sender: Keypair, dest_public: str, code: str,
                  issuer: str, amount: str) -> str:
        acct = self.server.load_account(sender.public_key)
        tx = (TransactionBuilder(acct, PASSPHRASE, base_fee=100_000)
              .append_payment_op(dest_public, Asset(code, issuer), amount)
              .set_timeout(180).build())
        tx.sign(sender)
        return self._submit_classic(tx)

    def _submit_classic(self, tx) -> str:
        resp = self.server.send_transaction(tx)
        if resp.status == "ERROR":
            raise RuntimeError(f"classic tx rejected: {resp.error_result_xdr}")
        for _ in range(60):
            r = requests.get(f"{HORIZON_URL}/transactions/{resp.hash}", timeout=20)
            if r.status_code == 200:
                if not r.json()["successful"]:
                    raise RuntimeError(f"classic tx failed: {resp.hash}")
                return resp.hash
            time.sleep(3)
        raise TimeoutError(f"timeout waiting for tx {resp.hash}")
