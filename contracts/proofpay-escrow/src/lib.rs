#![no_std]
//! ProofPay Agent Escrow — proof-gated settlement on Stellar (Soroban).
//!
//! x402 pays for a request. ProofPay locks funds for a *proven result*:
//! 1. Buyer creates an escrow, locking tokens in this contract and committing
//!    to `proof_hash` = SHA-256 of the expected proof/terms document.
//! 2. Seller submits the proof hash; it must match the commitment.
//! 3. Buyer releases funds to the seller once proof is submitted.
//! 4. If the deadline passes without release, buyer refunds in full.

use soroban_sdk::{
    contract, contracterror, contractimpl, contracttype, symbol_short, token, Address, Bytes,
    BytesN, Env,
};

#[contracterror]
#[derive(Copy, Clone, Debug, Eq, PartialEq, PartialOrd, Ord)]
#[repr(u32)]
pub enum Error {
    NotFound = 1,
    InvalidAmount = 2,
    InvalidDeadline = 3,
    WrongStatus = 4,
    ProofMismatch = 5,
    NotExpired = 6,
    Unauthorized = 7,
    AttestationRequired = 8,
    NoVerifier = 9,
}

#[contracttype]
#[derive(Clone, Debug, Eq, PartialEq)]
pub enum Status {
    Funded,
    ProofSubmitted,
    Released,
    Refunded,
}

#[contracttype]
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct Escrow {
    pub buyer: Address,
    pub seller: Address,
    pub token: Address,
    pub amount: i128,
    pub proof_hash: BytesN<32>,
    pub deadline: u64,
    pub status: Status,
    /// Optional Ed25519 verifier public key (v2 attested escrows).
    pub verifier: Option<BytesN<32>>,
    /// SHA-256 of canonical escrow terms the verifier attests to.
    pub terms_hash: Option<BytesN<32>>,
    /// True only after `submit_attestation` verifies the verifier signature
    /// inside this contract. Release is blocked until then (attested escrows).
    pub attested: bool,
}

#[contracttype]
pub enum DataKey {
    NextId,
    Escrow(u64),
}

const DAY_IN_LEDGERS: u32 = 17280;

#[contract]
pub struct ProofPayEscrow;

#[contractimpl]
impl ProofPayEscrow {
    /// Create and fund an escrow. Tokens move from buyer into this contract.
    pub fn create_escrow(
        env: Env,
        buyer: Address,
        seller: Address,
        token: Address,
        amount: i128,
        proof_hash: BytesN<32>,
        deadline: u64,
    ) -> Result<u64, Error> {
        Self::create_inner(env, buyer, seller, token, amount, proof_hash, deadline, None, None)
    }

    /// Create an attested escrow (v2): release additionally requires an
    /// Ed25519 attestation from `verifier_pubkey` over
    /// "proofpay-attestation/v2:" || escrow_id_be64 || terms_hash,
    /// verified inside this contract via `submit_attestation`.
    /// `terms_hash` is SHA-256 of the canonical terms document (contract id,
    /// buyer, seller, token, amount, proof hash, deadline, verdict=pass);
    /// see scripts/verifier_attestation.py `terms_hash()`.
    pub fn create_escrow_attested(
        env: Env,
        buyer: Address,
        seller: Address,
        token: Address,
        amount: i128,
        proof_hash: BytesN<32>,
        deadline: u64,
        verifier_pubkey: BytesN<32>,
        terms_hash: BytesN<32>,
    ) -> Result<u64, Error> {
        Self::create_inner(
            env,
            buyer,
            seller,
            token,
            amount,
            proof_hash,
            deadline,
            Some(verifier_pubkey),
            Some(terms_hash),
        )
    }

    fn create_inner(
        env: Env,
        buyer: Address,
        seller: Address,
        token: Address,
        amount: i128,
        proof_hash: BytesN<32>,
        deadline: u64,
        verifier: Option<BytesN<32>>,
        terms_hash: Option<BytesN<32>>,
    ) -> Result<u64, Error> {
        buyer.require_auth();
        if amount <= 0 {
            return Err(Error::InvalidAmount);
        }
        if deadline <= env.ledger().timestamp() {
            return Err(Error::InvalidDeadline);
        }
        token::Client::new(&env, &token).transfer(
            &buyer,
            &env.current_contract_address(),
            &amount,
        );

        let id: u64 = env.storage().instance().get(&DataKey::NextId).unwrap_or(0);
        let escrow = Escrow {
            buyer,
            seller,
            token,
            amount,
            proof_hash,
            deadline,
            status: Status::Funded,
            verifier,
            terms_hash,
            attested: false,
        };
        env.storage().persistent().set(&DataKey::Escrow(id), &escrow);
        env.storage()
            .persistent()
            .extend_ttl(&DataKey::Escrow(id), DAY_IN_LEDGERS, 30 * DAY_IN_LEDGERS);
        env.storage().instance().set(&DataKey::NextId, &(id + 1));
        env.events()
            .publish((symbol_short!("created"), id), escrow.amount);
        Ok(id)
    }

    /// Submit the verifier's Ed25519 signature. The contract itself verifies
    /// it against the stored verifier key and terms hash; an invalid
    /// signature traps (host ed25519_verify) and changes nothing. Anyone may
    /// relay a valid signature — it cannot be forged or replayed onto a
    /// different escrow id / terms hash.
    pub fn submit_attestation(
        env: Env,
        id: u64,
        signature: BytesN<64>,
    ) -> Result<(), Error> {
        let mut escrow = Self::load(&env, id)?;
        let verifier = escrow.verifier.clone().ok_or(Error::NoVerifier)?;
        let terms_hash = escrow.terms_hash.clone().ok_or(Error::NoVerifier)?;
        if escrow.status != Status::Funded && escrow.status != Status::ProofSubmitted {
            return Err(Error::WrongStatus);
        }
        let mut message = Bytes::from_slice(&env, b"proofpay-attestation/v2:");
        message.extend_from_slice(&id.to_be_bytes());
        message.extend_from_array(&terms_hash.to_array());
        env.crypto().ed25519_verify(&verifier, &message, &signature);
        escrow.attested = true;
        Self::save(&env, id, &escrow);
        env.events().publish((symbol_short!("attested"), id), ());
        Ok(())
    }

    /// Seller submits proof; hash must match the buyer's commitment.
    pub fn submit_proof(
        env: Env,
        seller: Address,
        id: u64,
        proof_hash: BytesN<32>,
    ) -> Result<(), Error> {
        seller.require_auth();
        let mut escrow = Self::load(&env, id)?;
        if escrow.seller != seller {
            return Err(Error::Unauthorized);
        }
        if escrow.status != Status::Funded {
            return Err(Error::WrongStatus);
        }
        if escrow.proof_hash != proof_hash {
            return Err(Error::ProofMismatch);
        }
        escrow.status = Status::ProofSubmitted;
        Self::save(&env, id, &escrow);
        env.events().publish((symbol_short!("proof"), id), ());
        Ok(())
    }

    /// Buyer releases locked funds to the seller after proof submission.
    pub fn release(env: Env, buyer: Address, id: u64) -> Result<(), Error> {
        buyer.require_auth();
        let mut escrow = Self::load(&env, id)?;
        if escrow.buyer != buyer {
            return Err(Error::Unauthorized);
        }
        if escrow.status != Status::ProofSubmitted {
            return Err(Error::WrongStatus);
        }
        if escrow.verifier.is_some() && !escrow.attested {
            return Err(Error::AttestationRequired);
        }
        escrow.status = Status::Released;
        Self::save(&env, id, &escrow);
        token::Client::new(&env, &escrow.token).transfer(
            &env.current_contract_address(),
            &escrow.seller,
            &escrow.amount,
        );
        env.events()
            .publish((symbol_short!("released"), id), escrow.amount);
        Ok(())
    }

    /// Buyer refunds in full after the deadline if funds were not released.
    pub fn refund(env: Env, buyer: Address, id: u64) -> Result<(), Error> {
        buyer.require_auth();
        let mut escrow = Self::load(&env, id)?;
        if escrow.buyer != buyer {
            return Err(Error::Unauthorized);
        }
        if escrow.status == Status::Released || escrow.status == Status::Refunded {
            return Err(Error::WrongStatus);
        }
        if env.ledger().timestamp() <= escrow.deadline {
            return Err(Error::NotExpired);
        }
        escrow.status = Status::Refunded;
        Self::save(&env, id, &escrow);
        token::Client::new(&env, &escrow.token).transfer(
            &env.current_contract_address(),
            &escrow.buyer,
            &escrow.amount,
        );
        env.events()
            .publish((symbol_short!("refunded"), id), escrow.amount);
        Ok(())
    }

    pub fn get_escrow(env: Env, id: u64) -> Result<Escrow, Error> {
        Self::load(&env, id)
    }

    pub fn escrow_count(env: Env) -> u64 {
        env.storage().instance().get(&DataKey::NextId).unwrap_or(0)
    }

    fn load(env: &Env, id: u64) -> Result<Escrow, Error> {
        env.storage()
            .persistent()
            .get(&DataKey::Escrow(id))
            .ok_or(Error::NotFound)
    }

    fn save(env: &Env, id: u64, escrow: &Escrow) {
        env.storage().persistent().set(&DataKey::Escrow(id), escrow);
        env.storage()
            .persistent()
            .extend_ttl(&DataKey::Escrow(id), DAY_IN_LEDGERS, 30 * DAY_IN_LEDGERS);
    }
}

#[cfg(test)]
mod test;
