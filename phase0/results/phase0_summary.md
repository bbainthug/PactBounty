# Phase 0 Summary — PactBounty CAW Verification

**Generated:** 2026-06-07T09:38:07.199175+00:00  
**Wallet:** `24050370-522e-497b-9ef1-8dc72ebf3349` · Chain: `SETH` (Sepolia testnet)  
**Pact:** `94981efb-5ab7-47e3-970b-a9177da3f534`  
**SDK:** `cobo-agentic-wallet` (async, Bearer `caw_` key)

## Step Results

| Step | Description | Result |
|------|-------------|--------|
| 1 | SDK read-only smoke test | ✅ PASS — wallet active, SETH 0.02, 4/4 calls ok |
| 2 | Pact create & mobile approval | ✅ PASS — `pending_approval` → `active` after owner approval |
| 3 | Positive policy transfer | ✅ PASS — transfer submitted within policy limits |
| 4 | Transaction tracking | ✅ PASS — on-chain confirmed, block 11007701 |
| 5 | Negative policy denial | ✅ PASS — `TRANSFER_LIMIT_EXCEEDED` 403, no on-chain tx |

## Key Evidence

| Item | Value |
|------|-------|
| TX Hash | `0xb684d10629d78b413c7eeeb79f1661dd9ab6504c1567a07e068bbdad08abf9fe` |
| Explorer | https://sepolia.etherscan.io/tx/0xb684d10629d78b413c7eeeb79f1661dd9ab6504c1567a07e068bbdad08abf9fe |
| Denial code | `TRANSFER_LIMIT_EXCEEDED` |
| Audit logs (total) | 50 entries |
| Audit logs (Phase 0) | 4 entries (positive + negative both recorded) |
| Pact events | 0 (agent key scope — expected) |
| Pact revoke | Requires human owner via Cobo App (by design) |

## Audit Log Evidence (Phase 0 Operations)

| Action | Result | Request ID | Time |
|--------|--------|------------|------|
| `transfer.initiate` | allowed | `pactbounty-phase0-positive-001` | 2026-06-07T09:14:39 |
| `user_transaction.read` | allowed | `pactbounty-phase0-positive-001` | 2026-06-07T09:19:22 |
| `transfer.initiate` | allowed | `pactbounty-phase0-negative-001` | 2026-06-07T09:27:43 |
| `user_transaction.read` | allowed | `pactbounty-phase0-negative-001` | 2026-06-07T09:27:44 |

> Note: negative test denial was enforced at policy layer (PolicyDeniedError 403 `TRANSFER_LIMIT_EXCEEDED`). The `transfer.initiate` audit entry records the permission check before policy evaluation — the policy denial itself is not a separate audit action in this CAW version.

## Architecture Decisions Validated

- `cobo_agentic_wallet.WalletAPIClient` (not `cobo_waas2`) is the correct SDK for CAW
- `caw_` prefixed keys are Bearer tokens, not Ed25519 hex private keys
- `transfer_tokens` requires explicit `src_addr`
- Policy rules schema: `{"effect", "when": {"chain_in", "token_in"}, "deny_if": {"amount_gt"}}`
- `revoke_pact` is owner-only — agent key returns 404 by design (security invariant)

## Pact Teardown

Pact `Phase0-ApprovalCheck` (`94981efb-...`) remains active.  
To revoke: open Cobo App → Pacts → Phase0-ApprovalCheck → Revoke.  
This is required before Phase 1 if a new pact with different policies is needed.

## Conclusion

**Phase 0: ✅ PASS**

All CAW SDK capabilities verified on Sepolia testnet. No mainnet assets used. No business logic implemented.
