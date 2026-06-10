# PactBounty — Demo Evidence Archive

Generated: 2026-06-08

## Phase 0 — Real CAW Testnet Evidence

All Phase 0 verification was performed on **Sepolia testnet** using real Cobo Agentic Wallet.
No mainnet assets were used. Evidence files are in `phase0/results/`.

### Key Identifiers

| Item | Value |
|------|-------|
| Wallet UUID | `24050370-522e-497b-9ef1-8dc72ebf3349` |
| ETH Address | `0x95484b476b20909a4cd7f1dd0e6d18fc888d1cd5` |
| Pact ID | `94981efb-5ab7-47e3-970b-a9177da3f534` |
| Cobo Transaction ID | `2bfe5431-1145-4e44-bbbf-b6218df31aea` |
| **Real Tx Hash** | `0xb684d10629d78b413c7eeeb79f1661dd9ab6504c1567a07e068bbdad08abf9fe` |
| Block Number | 11007701 |
| **Real Explorer URL** | https://sepolia.etherscan.io/tx/0xb684d10629d78b413c7eeeb79f1661dd9ab6504c1567a07e068bbdad08abf9fe |
| Chain | SETH (Sepolia) |
| Token | SETH |
| Amount (positive transfer) | 0.001 SETH |
| Policy deny limit | 0.001 SETH |
| Denial code | `TRANSFER_LIMIT_EXCEEDED` |
| Phase 0 conclusion | **PASS** |

### Phase 0 Step Results

| Step | File | Result |
|------|------|--------|
| SDK read-only smoke | `read_only_smoke.json` | PASS — wallet active, balance 0.02 SETH |
| Pact create & mobile approval | `pact_approval_check.json` | PASS — final_status=active |
| Positive policy transfer | `positive_policy_transfer.json` | PASS — sdk_call_status=ok |
| Transaction tracking | `transaction_tracking_positive.json` | PASS — tracking_status=confirmed |
| Negative policy denial | `negative_policy_transfer.json` | PASS — negative_test_passed=true |
| Phase 0 wrapup | `phase0_summary.json` | phase0_conclusion=PASS |

---

## Phase 4 Demo — Local Simulation Evidence

The demo flow generates **local simulation only** — no real CAW writes, no real transfer.

### Demo Flow State Sequence

```
DRAFT → OPEN → IN_REVIEW(v1) → acceptance FAIL → feedback(6 items) →
OPEN → IN_REVIEW(v2) → acceptance PASS → ACCEPTED →
awaiting_human_approval → [human confirm simulated] →
settlement confirmed (local only)
```

### Demo Receipt (Local Simulation)

| Field | Value |
|-------|-------|
| Receipt ID | `rcpt-intent-demo-task-001` |
| Tx Hash | `0xdemo-tx-hash-local-only` |
| Explorer URL | `[local simulation — not a real on-chain tx]` |
| Amount | 0.001 SETH |
| Status | confirmed (local) |

> **This is NOT a real on-chain transaction.** The receipt is generated locally by the
> `SettlementRegistry` to demonstrate the settlement flow. Contrast with the real Phase 0
> tx hash above.

### Demo Audit Log (15 events)

```
task_created → status_open → status_in_review → submission_v1_saved →
acceptance_v1 → feedback_generated → status_open → status_in_review →
submission_v2_saved → acceptance_v2 → status_accepted → diff_computed →
awaiting_human_approval → settlement_intent_created → settlement_confirmed
```

---

## Test Suite Evidence

```
437 passed, 2 skipped（当前基线）
  2 skipped = LLM integration tests (auto-skip when DEEPSEEK_API_KEY / OPENAI_API_KEY absent)
```

Run: `.venv/bin/python -m pytest tests/ -v`

---

## Security Summary

- No API key was printed or saved in any evidence file
- No new Pact was created during demo runs
- No real transfer was initiated during demo runs
- No Streamlit or UI triggers real CAW operations
- All demo settlements are local simulation, clearly labeled
- Human confirmation is required before any settlement path runs
