# PactBounty Progress

## Phase 0 — CAW SDK Smoke Test ✅ COMPLETE

### Completed Steps
| Step | File | Status | Key Evidence |
|------|------|--------|--------------|
| 1: Read-only smoke | `phase0/phase0_smoke.py` | ✅ PASS | wallet active, SETH balance 0.02, 4/4 calls ok |
| 2: Pact create & approval | `phase0/pact_approval_check.py` | ✅ PASS | pact_id `94981efb-...`, approved via mobile, status=active |
| 3: Positive policy transfer | `phase0/positive_policy_transfer.py` | ✅ PASS | cobo_tx `2bfe5431-...`, status=ok |
| 4: Transaction tracking | `phase0/transaction_tracking_positive.py` | ✅ PASS | tx hash `0xb684d1...`, block 11007701, status=Success |
| 5: Negative policy test | `phase0/negative_policy_transfer.py` | ✅ PASS | `TRANSFER_LIMIT_EXCEEDED` 403, no on-chain tx |

### Key Identifiers
- wallet_uuid: `24050370-522e-497b-9ef1-8dc72ebf3349`
- pact_id: `94981efb-5ab7-47e3-970b-a9177da3f534`
- ETH address: `0x95484b476b20909a4cd7f1dd0e6d18fc888d1cd5`
- chain: SETH (Sepolia), token: SETH
- SDK: `cobo-agentic-wallet` (async, Bearer `caw_` key)
- venv: `.venv/bin/python3`

### Architecture Decisions
- Use `cobo_agentic_wallet.WalletAPIClient` (not `cobo_waas2`)
- `caw_` prefixed keys are Bearer tokens, not Ed25519 hex keys
- `transfer_tokens` requires `src_addr` explicitly
- Policy rules schema: `{"effect","when":{"chain_in","token_in"},"deny_if":{"amount_gt"}}`
- `completion_conditions: [{type: manual}]` prevents auto-complete

## Phase 1 — Engineering Skeleton & Config Baseline ✅ COMPLETE

### Completed Steps
| Step | File/Dir | Status |
|------|----------|--------|
| pyproject.toml (deps + pytest config) | `pyproject.toml` | ✅ |
| src package entry point | `src/pactbounty/__init__.py` | ✅ |
| Centralised config module | `src/pactbounty/config.py` | ✅ |
| phase0 importable as package | `phase0/__init__.py` | ✅ |
| .gitignore hardened | `.gitignore` | ✅ |
| .env.example added | `.env.example` | ✅ |
| Config & redact tests | `tests/test_config.py` | ✅ 12/12 |
| Phase 0 evidence tests | `tests/test_phase0_evidence.py` | ✅ 30/30 |
| Existing smoke tests | `tests/test_phase0_smoke.py` | ✅ 6/6 |
| README updated | `README.md` | ✅ |

### Test baseline: 48/48 passed — `.venv/bin/python -m pytest tests/ -v`

## Phase 2 — TBD
