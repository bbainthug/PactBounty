# PactBounty — 证据索引 / Evidence Index

> 集中索引所有证据：真实 CAW 链上记录、本地模拟记录、测试覆盖、关键文档。
> Central index of all evidence: real CAW on-chain records, local simulation records, test coverage, and key documentation.

---

## 真实 CAW 证据（Phase 0，Sepolia 测试网）/ Real CAW Evidence

> ⚠️ 这些是 Phase 0 CAW SDK 集成测试的真实链上记录。**Demo 模式不重新执行这些脚本。**
> These are genuine on-chain records from Phase 0 CAW SDK integration testing.
> **They are not re-executed in demo mode.**

| Evidence | File | Key Value |
|----------|------|-----------|
| Wallet smoke test | `phase0/results/read_only_smoke.json` | wallet active, SETH balance 0.02 |
| Pact creation & approval | `phase0/results/pact_approval_check.json` | pact_id: `94981efb-5ab7-47e3-970b-a9177da3f534`, status: active |
| Positive policy transfer | `phase0/results/positive_policy_transfer.json` | cobo_tx: `2bfe5431-...`, status: ok |
| Transaction tracking | `phase0/results/transaction_tracking_positive.json` | tx hash: `0xb684d1...`, block 11007701, Success |
| Negative policy transfer | `phase0/results/negative_policy_transfer.json` | denial: TRANSFER_LIMIT_EXCEEDED, no on-chain tx |
| Summary (JSON) | `phase0/results/phase0_summary.json` | all 5 steps pass |
| Summary (markdown) | `phase0/results/phase0_summary.md` | human-readable |

**Real tx hash:**
```
0xb684d10629d78b413c7eeeb79f1661dd9ab6504c1567a07e068bbdad08abf9fe
```

**Real Etherscan URL:**
```
https://sepolia.etherscan.io/tx/0xb684d10629d78b413c7eeeb79f1661dd9ab6504c1567a07e068bbdad08abf9fe
```

**CAW Identifiers:**
- wallet_uuid: `24050370-522e-497b-9ef1-8dc72ebf3349`
- pact_id: `94981efb-5ab7-47e3-970b-a9177da3f534`
- ETH address: `0x95484b476b20909a4cd7f1dd0e6d18fc888d1cd5`
- Chain: SETH (Sepolia), Token: SETH

---

## 本地模拟证据（Demo 路径）/ Local Simulation Evidence

> ⚠️ 以下记录由 demo 本地生成，**不是真实链上交易**。
> These are generated locally during demo runs. They are **not real on-chain transactions**.

| Item | Value | Label |
|------|-------|-------|
| Demo tx hash | `0xdemo-local-simulated-tx` | `[local simulation — not a real on-chain tx]` |
| Demo cobo tx ID | `cobo-demo-local-sim` | local only |
| Explorer URL | `[local simulation — not a real on-chain tx]` | no etherscan.io link |
| Settlement mode | STUB (in-memory fixtures) | no CAW API calls |

---

## Demo Submission Samples

| File | Description | Acceptance Result |
|------|-------------|-------------------|
| `samples/reports/demo_v1_report.md` | 154 words, factual errors | FAIL (word_count, mechanism, factual_conflicts) |
| `samples/reports/demo_v2_report.md` | 865 words, corrected | PASS (all 12 checks) |
| `samples/reports/pass_restaking_report.md` | 800+ word passing fixture | PASS |
| `samples/reports/fail_word_count.md` | Fixture for word count failure | FAIL (word_count) |
| `samples/reports/fail_required_sections.md` | Missing sections fixture | FAIL (required_sections) |
| `samples/reports/fail_protocol_coverage.md` | Missing protocol names | FAIL (protocol_coverage) |
| `samples/reports/fail_references.md` | No citation indicators | FAIL (references) |
| `samples/reports/fail_placeholders.md` | Contains TODO/TBD | FAIL (no_placeholders) |
| `samples/reports/semantic_pass_report.md` | Semantic-focused passing | PASS |
| `samples/reports/semantic_fail_report.md` | Semantic-focused failing | FAIL (semantic) |

---

## Semantic Checker Reference

| File | Purpose |
|------|---------|
| `reference_docs/restaking_brief.md` | Ground truth for semantic checker — EigenLayer/Symbiotic/Karak/Babylon facts, known conflict claims |

---

## Test Coverage

| Test File | What It Covers | Count |
|-----------|----------------|-------|
| `tests/test_phase0_evidence.py` | Phase 0 JSON files present and valid | 30 |
| `tests/test_phase0_smoke.py` | Phase 0 script importability | 6 |
| `tests/test_config.py` | Config loading, key redaction | 12 |
| `tests/test_models.py` | Pydantic models, state machine | 25 |
| `tests/test_store.py` | File persistence, idempotency | 26 |
| `tests/test_deterministic.py` | 6 hard acceptance rules | 36 |
| `tests/test_semantic.py` | 6 semantic dimensions (+ 2 skipped) | 33+2s |
| `tests/test_feedback.py` | 12 feedback failure modes | 47 |
| `tests/test_diff.py` | v1/v2 diff engine | 35 |
| `tests/test_report.py` | Comprehensive acceptance report | 28 |
| `tests/test_caw_boundary.py` | CAW boundary 3 modes | 32 |
| `tests/test_policy.py` | 8 policy checks | 24 |
| `tests/test_settlement.py` | Settlement idempotency | 20 |
| `tests/test_replay.py` | Phase 0 replay verification | 22 |
| `tests/test_orchestrator.py` | Task flow orchestration | 12 |
| `tests/test_approval.py` | Payment proposal generation | 13 |
| `tests/test_settlement_flow.py` | Settlement flow + recovery | 13 |
| `tests/test_smoke.py` | Streamlit/CLI launch smoke | 15 |
| **Total** | | **437 passed, 2 skipped** |

---

## 关键文档 / Key Documentation

| File | Purpose / 用途 |
|------|---------|
| `README.md` | Project overview, security boundaries, setup, run instructions |
| `PROGRESS.md` | All phases completion records with test baselines |
| `docs/handoff-context.md` | Next-session onboarding document |
| `docs/demo-script.md` | 3-5 minute judge demo pitch |
| `docs/judge-run-checklist.md` | Step-by-step judge verification guide |
| `docs/evidence-index.md` | This file — central evidence index |
| `phase0/results/llm_smoke_evidence.json` | DeepSeek live LLM smoke 脱敏证据（provider, model, dimension, passed, score, no_api_key） |
| `phase0/results/business_flow_caw_settlement.json` | 业务闭环真实 CAW 结算证据（idempotency_key, tx_hash, cobo_tx_id, safety_properties） |
| `docs/demo_evidence_archive.md` | Real Phase 0 vs local simulation comparison table |
| `docs/project-plan.md` | Full phase task breakdown with acceptance criteria |
| `PROJECT_SUMMARY.md` | Architecture snapshot and key identifiers |

---

## Git Baseline

| Commit | Description |
|--------|-------------|
| HEAD (latest) | Judge-Ready Demo Package |
| `261e573` | docs: add handoff-context.md |
| `2045f6c` | fix: Phase 5 Streamlit launch smoke hardening (code feature baseline) |
| `718d79f` | docs: Phase 5 Task 4 — final demo rehearsal and evidence archive |
