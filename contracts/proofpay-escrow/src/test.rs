use super::*;
use soroban_sdk::{
    testutils::{Address as _, Ledger},
    token, Address, BytesN, Env,
};

fn setup() -> (Env, Address, Address, Address, Address, ProofPayEscrowClient<'static>) {
    let env = Env::default();
    env.mock_all_auths();
    env.ledger().set_timestamp(1_700_000_000);

    let buyer = Address::generate(&env);
    let seller = Address::generate(&env);
    let admin = Address::generate(&env);
    let sac = env.register_stellar_asset_contract_v2(admin.clone());
    let token_addr = sac.address();
    token::StellarAssetClient::new(&env, &token_addr).mint(&buyer, &10_000_000_000); // 1000 XLM (7dp)

    let contract_id = env.register(ProofPayEscrow, ());
    let client = ProofPayEscrowClient::new(&env, &contract_id);
    (env, buyer, seller, token_addr, contract_id, client)
}

fn proof_hash(env: &Env) -> BytesN<32> {
    BytesN::from_array(env, &[7u8; 32])
}

#[test]
fn happy_path_fund_proof_release() {
    let (env, buyer, seller, token_addr, contract_id, client) = setup();
    let token_client = token::Client::new(&env, &token_addr);
    let amount: i128 = 100_000_000; // 10 XLM
    let deadline = env.ledger().timestamp() + 3600;

    let id = client.create_escrow(&buyer, &seller, &token_addr, &amount, &proof_hash(&env), &deadline);
    assert_eq!(id, 0);
    assert_eq!(token_client.balance(&contract_id), amount);
    assert_eq!(client.get_escrow(&id).status, Status::Funded);

    client.submit_proof(&seller, &id, &proof_hash(&env));
    assert_eq!(client.get_escrow(&id).status, Status::ProofSubmitted);

    client.release(&buyer, &id);
    assert_eq!(client.get_escrow(&id).status, Status::Released);
    assert_eq!(token_client.balance(&seller), amount);
    assert_eq!(token_client.balance(&contract_id), 0);
}

#[test]
fn refund_after_deadline() {
    let (env, buyer, seller, token_addr, contract_id, client) = setup();
    let token_client = token::Client::new(&env, &token_addr);
    let amount: i128 = 50_000_000;
    let deadline = env.ledger().timestamp() + 3600;
    let buyer_before = token_client.balance(&buyer);

    let id = client.create_escrow(&buyer, &seller, &token_addr, &amount, &proof_hash(&env), &deadline);
    assert_eq!(token_client.balance(&buyer), buyer_before - amount);

    // Too early: refund must fail.
    assert!(client.try_refund(&buyer, &id).is_err());

    env.ledger().set_timestamp(deadline + 1);
    client.refund(&buyer, &id);
    assert_eq!(client.get_escrow(&id).status, Status::Refunded);
    assert_eq!(token_client.balance(&buyer), buyer_before);
    assert_eq!(token_client.balance(&contract_id), 0);
}

#[test]
fn wrong_proof_and_early_release_rejected() {
    let (env, buyer, seller, token_addr, _contract_id, client) = setup();
    let amount: i128 = 10_000_000;
    let deadline = env.ledger().timestamp() + 3600;
    let id = client.create_escrow(&buyer, &seller, &token_addr, &amount, &proof_hash(&env), &deadline);

    let wrong = BytesN::from_array(&env, &[9u8; 32]);
    assert_eq!(
        client.try_submit_proof(&seller, &id, &wrong),
        Err(Ok(Error::ProofMismatch))
    );
    // Release before proof must fail.
    assert!(client.try_release(&buyer, &id).is_err());
    // Double-spend guard: after refund, release must fail.
    env.ledger().set_timestamp(deadline + 1);
    client.refund(&buyer, &id);
    assert!(client.try_release(&buyer, &id).is_err());
    assert!(client.try_refund(&buyer, &id).is_err());
}

// ---- P0 hardening tests (22/12/2026) ----

#[test]
fn invalid_amount_rejected() {
    let (env, buyer, seller, token_addr, _cid, client) = setup();
    let deadline = env.ledger().timestamp() + 3600;
    assert_eq!(
        client.try_create_escrow(&buyer, &seller, &token_addr, &0, &proof_hash(&env), &deadline),
        Err(Ok(Error::InvalidAmount))
    );
    assert_eq!(
        client.try_create_escrow(&buyer, &seller, &token_addr, &-5, &proof_hash(&env), &deadline),
        Err(Ok(Error::InvalidAmount))
    );
}

#[test]
fn past_or_current_deadline_rejected() {
    let (env, buyer, seller, token_addr, _cid, client) = setup();
    let now = env.ledger().timestamp();
    assert_eq!(
        client.try_create_escrow(&buyer, &seller, &token_addr, &1000, &proof_hash(&env), &now),
        Err(Ok(Error::InvalidDeadline))
    );
    assert_eq!(
        client.try_create_escrow(&buyer, &seller, &token_addr, &1000, &proof_hash(&env), &(now - 1)),
        Err(Ok(Error::InvalidDeadline))
    );
}

#[test]
fn unknown_escrow_not_found() {
    let (_env, buyer, _seller, _token, _cid, client) = setup();
    assert_eq!(client.try_get_escrow(&999), Err(Ok(Error::NotFound)));
    assert_eq!(client.try_release(&buyer, &999), Err(Ok(Error::NotFound)));
    assert_eq!(client.try_refund(&buyer, &999), Err(Ok(Error::NotFound)));
}

#[test]
fn only_seller_can_submit_proof() {
    let (env, buyer, seller, token_addr, _cid, client) = setup();
    let deadline = env.ledger().timestamp() + 3600;
    let id = client.create_escrow(&buyer, &seller, &token_addr, &1000, &proof_hash(&env), &deadline);
    // Buyer (or anyone else) submitting proof is unauthorized.
    assert_eq!(
        client.try_submit_proof(&buyer, &id, &proof_hash(&env)),
        Err(Ok(Error::Unauthorized))
    );
    assert_eq!(client.get_escrow(&id).status, Status::Funded);
}

#[test]
fn only_buyer_can_release_or_refund() {
    let (env, buyer, seller, token_addr, _cid, client) = setup();
    let deadline = env.ledger().timestamp() + 3600;
    let id = client.create_escrow(&buyer, &seller, &token_addr, &1000, &proof_hash(&env), &deadline);
    client.submit_proof(&seller, &id, &proof_hash(&env));
    assert_eq!(client.try_release(&seller, &id), Err(Ok(Error::Unauthorized)));
    env.ledger().set_timestamp(deadline + 1);
    assert_eq!(client.try_refund(&seller, &id), Err(Ok(Error::Unauthorized)));
}

#[test]
fn double_release_and_replay_rejected() {
    let (env, buyer, seller, token_addr, _cid, client) = setup();
    let deadline = env.ledger().timestamp() + 3600;
    let id = client.create_escrow(&buyer, &seller, &token_addr, &1000, &proof_hash(&env), &deadline);
    client.submit_proof(&seller, &id, &proof_hash(&env));
    // Replay submit_proof after ProofSubmitted.
    assert_eq!(
        client.try_submit_proof(&seller, &id, &proof_hash(&env)),
        Err(Ok(Error::WrongStatus))
    );
    client.release(&buyer, &id);
    assert_eq!(client.try_release(&buyer, &id), Err(Ok(Error::WrongStatus)));
    env.ledger().set_timestamp(deadline + 1);
    assert_eq!(client.try_refund(&buyer, &id), Err(Ok(Error::WrongStatus)));
}

#[test]
fn refund_at_exact_deadline_rejected_then_allowed() {
    let (env, buyer, seller, token_addr, _cid, client) = setup();
    let deadline = env.ledger().timestamp() + 3600;
    let id = client.create_escrow(&buyer, &seller, &token_addr, &1000, &proof_hash(&env), &deadline);
    env.ledger().set_timestamp(deadline);
    assert_eq!(client.try_refund(&buyer, &id), Err(Ok(Error::NotExpired)));
    env.ledger().set_timestamp(deadline + 1);
    client.refund(&buyer, &id);
    assert_eq!(client.get_escrow(&id).status, Status::Refunded);
}

#[test]
fn refund_after_proof_submitted_past_deadline() {
    // Buyer never releases even though proof arrived: refund still works,
    // seller cannot force release. (Known buyer-griefing limit, see threat model.)
    let (env, buyer, seller, token_addr, contract_id, client) = setup();
    let token_client = token::Client::new(&env, &token_addr);
    let deadline = env.ledger().timestamp() + 3600;
    let id = client.create_escrow(&buyer, &seller, &token_addr, &1000, &proof_hash(&env), &deadline);
    client.submit_proof(&seller, &id, &proof_hash(&env));
    env.ledger().set_timestamp(deadline + 1);
    client.refund(&buyer, &id);
    assert_eq!(token_client.balance(&contract_id), 0);
    assert_eq!(token_client.balance(&seller), 0);
}

#[test]
fn escrow_ids_increment_and_isolate() {
    let (env, buyer, seller, token_addr, contract_id, client) = setup();
    let token_client = token::Client::new(&env, &token_addr);
    let deadline = env.ledger().timestamp() + 3600;
    let a = client.create_escrow(&buyer, &seller, &token_addr, &1000, &proof_hash(&env), &deadline);
    let b = client.create_escrow(&buyer, &seller, &token_addr, &2000, &proof_hash(&env), &deadline);
    assert_eq!((a, b, client.escrow_count()), (0, 1, 2));
    client.submit_proof(&seller, &a, &proof_hash(&env));
    client.release(&buyer, &a);
    // Escrow b untouched by a's release.
    assert_eq!(client.get_escrow(&b).status, Status::Funded);
    assert_eq!(token_client.balance(&contract_id), 2000);
    assert_eq!(token_client.balance(&seller), 1000);
}

#[test]
fn escrow_fields_recorded_exactly() {
    let (env, buyer, seller, token_addr, _cid, client) = setup();
    let deadline = env.ledger().timestamp() + 7200;
    let id = client.create_escrow(&buyer, &seller, &token_addr, &123_456, &proof_hash(&env), &deadline);
    let e = client.get_escrow(&id);
    assert_eq!(e.buyer, buyer);
    assert_eq!(e.seller, seller);
    assert_eq!(e.token, token_addr);
    assert_eq!(e.amount, 123_456);
    assert_eq!(e.deadline, deadline);
    assert_eq!(e.proof_hash, proof_hash(&env));
}

#[test]
fn release_pays_exact_amount_not_more() {
    let (env, buyer, seller, token_addr, contract_id, client) = setup();
    let token_client = token::Client::new(&env, &token_addr);
    let deadline = env.ledger().timestamp() + 3600;
    // Two escrows; releasing one must not drain the other.
    let a = client.create_escrow(&buyer, &seller, &token_addr, &777, &proof_hash(&env), &deadline);
    let _b = client.create_escrow(&buyer, &seller, &token_addr, &333, &proof_hash(&env), &deadline);
    client.submit_proof(&seller, &a, &proof_hash(&env));
    client.release(&buyer, &a);
    assert_eq!(token_client.balance(&seller), 777);
    assert_eq!(token_client.balance(&contract_id), 333);
}
