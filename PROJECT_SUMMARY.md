# PactBounty — Project Summary

**Last updated:** 2026-06-07  
**Test baseline:** 310 passed, 2 skipped — `.venv/bin/python -m pytest tests/ -v`  
**Latest commit:** `5fd79f6 feat: Phase 3 CAW integration boundary baseline`

---

## Architecture (Frozen)

Frozen spec: `docs/architecture-v3.2.docx`  
Project plan: `docs/project-plan.md`

```
src/pactbounty/
├── config.py           # CAWConfig, load_config(), redact_secret()
├── models.py           # BountyTask, Submission, AcceptanceResult, PactSummary,
│                       # PolicyCheckSummary, SettlementReceipt, AuditEvent
│                       # BountyStatus + ALLOWED_TRANSITIONS state machine
├── store.py            # TaskStore — file-based CRUD, status transitions,
│                       # DataExistsError / InvalidStatusTransitionError / TaskNotFoundError
├── acceptance/
│   ├── deterministic.py  # 6 hard rules: word_count, required_sections,
│   │                     # protocol_coverage, references, no_placeholders,
│   │                     # no_duplicate_stuffing; AcceptanceConfig injectable
│   ├── semantic.py       # SemanticChecker(6 dims), OpenAIClient, LLMUnavailableError
│   │                     # injectable LLMClient protocol; offline via MockLLMClient
│   ├── feedback.py       # generate_feedback() → FeedbackReport; template + LLM paths
│   │                     # disclaimer: no payment promise, no final-arbiter claim
│   ├── diff.py           # diff_versions() → VersionDiffResult; Jaccard(threshold=0.8)
│   │                     # added/removed/changed/unchanged sections; fixed/remaining issues
│   └── report.py         # generate_report() → AcceptanceReport; bundles all 4 above
│                         # as_text() for Demo; summary() JSON-serialisable
└── caw/
    └── boundary.py       # load_boundary(mode) → CAWBoundarySummary
                          # REPLAY: Phase 0 evidence files (default, offline)
                          # STUB: in-memory fixtures (unit tests)
                          # LIVE: read-only SDK (requires async + API key)
                          # BoundaryError on missing/incomplete evidence
```

---

## Key Identifiers (Phase 0 — Sepolia testnet)

| Key | Value |
|-----|-------|
| wallet_uuid | `24050370-522e-497b-9ef1-8dc72ebf3349` |
| pact_id | `94981efb-5ab7-47e3-970b-a9177da3f534` |
| ETH address | `0x95484b476b20909a4cd7f1dd0e6d18fc888d1cd5` |
| cobo_tx (positive) | `2bfe5431-1145-4e44-bbbf-b6218df31aea` |
| tx_hash | `0xb684d10629d78b413c7eeeb79f1661dd9ab6504c1567a07e068bbdad08abf9fe` |
| chain / token | SETH (Sepolia) |
| SDK | `cobo-agentic-wallet` (async, Bearer `caw_` key) |

---

## Completed Modules

| Phase | Module | Tests |
|-------|--------|-------|
| P0 | CAW SDK verification (5 scripts + evidence) | 36/36 |
| P1 | `config.py` — CAWConfig, redact_secret | 12/12 |
| P1 | `models.py` + `store.py` — data contracts + persistence | 51/51 |
| P2 | `acceptance/deterministic.py` | 36/36 |
| P2 | `acceptance/semantic.py` | 33/33 + 2 skipped |
| P2 | `acceptance/feedback.py` | 47/47 |
| P2 | `acceptance/diff.py` | 35/35 |
| P2 | `acceptance/report.py` | 28/28 |
| P3 | `caw/boundary.py` | 32/32 |

---

## Code Conventions

- Amount fields: **decimal string** (`"0.001"`), never float — enforced by Pydantic validators
- API key: never printed; always `redact_secret()` or `<present>` in output
- Status transitions: enforced via `ALLOWED_TRANSITIONS` dict + `InvalidStatusTransitionError`
- No silent overwrite: `DataExistsError` on duplicate `create_*` calls
- Audit events: append-only JSONL
- LLM: injectable `LLMClient` protocol; `LLMUnavailableError` when key absent
- Tests: all default offline; LLM integration tests `@pytest.mark.skipif(not _HAS_API_KEY)`
- `data/` directory is gitignored; test data uses pytest `tmp_path`

---

## Samples & Reference

```
samples/reports/
├── pass_restaking_report.md       # deterministic PASS (806 words)
├── fail_too_short.md              # word_count FAIL
├── fail_missing_sections.md       # required_sections FAIL
├── fail_insufficient_protocols.md # protocol_coverage FAIL
├── fail_has_placeholders.md       # no_placeholders FAIL
├── fail_duplicate_stuffing.md     # no_duplicate_stuffing FAIL
├── semantic_pass_report.md        # semantic PASS fixture
├── semantic_fail_report.md        # semantic FAIL + factual errors
├── demo_v1_report.md              # demo chain v1 (154 words, errors)
└── demo_v2_report.md              # demo chain v2 (865 words, corrected)

reference_docs/
└── restaking_brief.md             # ground truth for semantic checker
```

---

## Phase Completion Status

| Phase | Status | Next |
|-------|--------|------|
| Phase 0 — CAW SDK verification | ✅ COMPLETE | — |
| Phase 1 — Engineering skeleton + data contracts | ✅ COMPLETE | — |
| Phase 2 — Full acceptance engine | ✅ COMPLETE | — |
| Phase 3 — CAW integration boundary | 🔄 IN PROGRESS | Local business policy |
| Phase 3 — Local business policy baseline | ⏳ NEXT | |
| Phase 3 — Settlement idempotency baseline | ⏳ | |
| Phase 3 — Fund-side replay verification | ⏳ | |
| Phase 4 — Task flow orchestration | ⏳ | |
| Phase 4 — Human approval + payment proposal | ⏳ | |
| Phase 5 — Streamlit 5-page Demo UI | ⏳ | |

---

## Known TODOs / Gaps

1. **Local business policy** (`phase3/policy.py`) — pre-payment checks not yet implemented
2. **Settlement idempotency** — `request_id` dedup, receipt persistence not yet implemented
3. **Streamlit UI** — Phase 5, not started
4. **OPENAI_API_KEY** — semantic integration tests skip if absent; 2 tests perpetually skipped in CI without key
5. **demo_v2 semantic** — integration test uses mock; real LLM verdict unverified
