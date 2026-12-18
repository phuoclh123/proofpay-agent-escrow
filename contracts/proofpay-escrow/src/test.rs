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
