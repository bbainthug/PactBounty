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

## Phase 1 — Data Contracts & Local Persistence Baseline ✅ COMPLETE

### Completed Steps
| Step | File | Status |
|------|------|--------|
| Core data models (Pydantic) | `src/pactbounty/models.py` | ✅ |
| File-based persistence | `src/pactbounty/store.py` | ✅ |
| Model tests | `tests/test_models.py` | ✅ 25/25 |
| Store tests | `tests/test_store.py` | ✅ 26/26 |

### Data Contract Summary
- `BountyTask` — amount as decimal string, required fields, status enum
- `Submission` — version ≥ 1, per-task versioned files
- `AcceptanceResult` / `PactSummary` / `PolicyCheckSummary` / `SettlementReceipt` / `AuditEvent`
- `ALLOWED_TRANSITIONS` — enforced state machine (draft→open→in_review→accepted→settled)
- `DataExistsError` — no silent overwrite
- `InvalidStatusTransitionError` — no illegal transitions
- Audit events: JSONL append-only

### Test baseline: 99/99 passed — `.venv/bin/python -m pytest tests/ -v`

## Phase 2 — Deterministic Acceptance Baseline ✅ COMPLETE

### Completed Steps
| Step | File | Status |
|------|------|--------|
| Deterministic checker | `src/pactbounty/acceptance/deterministic.py` | ✅ |
| Pass fixture | `samples/reports/pass_restaking_report.md` | ✅ |
| Fail fixtures (×4) | `samples/reports/fail_*.md` | ✅ |
| Deterministic tests | `tests/test_deterministic.py` | ✅ 36/36 |

### Rules Covered
| Rule ID | Description |
|---------|-------------|
| `word_count` | Minimum 800 words |
| `required_sections` | introduction, protocol, risk, conclusion present |
| `protocol_coverage` | ≥2 known restaking protocols named |
| `references` | ≥3 reference indicators (URLs, [N], citations) |
| `no_placeholders` | No TODO/FIXME/TBD/[INSERT]/empty sections |
| `no_duplicate_stuffing` | Duplicate line ratio ≤15% |

### Test baseline: 135/135 passed — `.venv/bin/python -m pytest tests/ -v`

## Phase 2 — Semantic Acceptance Baseline ✅ COMPLETE

### Completed Steps
| Step | File | Status |
|------|------|--------|
| Reference brief | `reference_docs/restaking_brief.md` | ✅ |
| Semantic checker | `src/pactbounty/acceptance/semantic.py` | ✅ |
| Semantic pass fixture | `samples/reports/semantic_pass_report.md` | ✅ |
| Semantic fail fixture | `samples/reports/semantic_fail_report.md` | ✅ |
| Semantic tests | `tests/test_semantic.py` | ✅ 33/33 + 2 skipped |

### Dimensions Covered
| Dimension | Description |
|-----------|-------------|
| `mechanism_explanation` | Explains AVS, slashing, ETH reuse mechanics |
| `protocol_comparison` | Substantive architectural diff ≥2 protocols |
| `risk_specificity` | Concrete risks (contagion, LRT depeg, etc.) |
| `task_brief_alignment` | Addresses all 4 brief questions |
| `reference_material_usage` | Grounded in verifiable facts |
| `factual_conflicts` | No incorrect claims vs reference brief |

### LLM handling
- Key present: uses OpenAIClient (gpt-4o-mini, JSON mode)
- Key absent: raises LLMUnavailableError; inject MockLLMClient for offline tests
- Integration tests auto-skip when OPENAI_API_KEY absent

### Test baseline: 168/168 passed, 2 skipped — `.venv/bin/python -m pytest tests/ -v`

## Phase 2 — Revision Feedback Generation Baseline ✅ COMPLETE

### Completed Steps
| Step | File | Status |
|------|------|--------|
| Feedback engine | `src/pactbounty/acceptance/feedback.py` | ✅ |
| Feedback tests | `tests/test_feedback.py` | ✅ 47/47 |

### Failure Modes Covered
| Source | Rule / Dimension | Template |
|--------|-----------------|---------|
| deterministic | `word_count` | ✅ |
| deterministic | `required_sections` | ✅ |
| deterministic | `protocol_coverage` | ✅ |
| deterministic | `references` | ✅ |
| deterministic | `no_placeholders` | ✅ |
| deterministic | `no_duplicate_stuffing` | ✅ |
| semantic | `mechanism_explanation` | ✅ |
| semantic | `protocol_comparison` | ✅ |
| semantic | `risk_specificity` | ✅ |
| semantic | `task_brief_alignment` | ✅ |
| semantic | `reference_material_usage` | ✅ |
| semantic | `factual_conflicts` | ✅ |

### Key Properties
- Disclaimer present: no payment promise, no final-arbiter claim
- Template path fully offline
- LLM-enhanced path: optional, falls back to template on error
- `as_text()` for human-readable submission to submitter

### Test baseline: 215/215 passed, 2 skipped — `.venv/bin/python -m pytest tests/ -v`

## Phase 2 — v1/v2 Version Diff Baseline ✅ COMPLETE

### Completed Steps
| Step | File | Status |
|------|------|--------|
| Diff engine | `src/pactbounty/acceptance/diff.py` | ✅ |
| Demo v1 sample | `samples/reports/demo_v1_report.md` | ✅ |
| Demo v2 sample | `samples/reports/demo_v2_report.md` | ✅ |
| Diff tests | `tests/test_diff.py` | ✅ 35/35 |

### Capabilities
- Section detection via markdown headings
- Jaccard similarity for change significance (threshold 0.8)
- Added / removed / changed / unchanged section classification
- Fixed / remaining / new-regression issue tracking (from det+sem results)
- `unchanged` flag for no-op submissions
- `summary_text()` human-readable output for Demo
- `summary()` dict for programmatic use

### Test baseline: 250/250 passed, 2 skipped — `.venv/bin/python -m pytest tests/ -v`

## Phase 2 — Comprehensive Acceptance Report Baseline ✅ COMPLETE

### Completed Steps
| Step | File | Status |
|------|------|--------|
| Comprehensive report engine | `src/pactbounty/acceptance/report.py` | ✅ |
| demo_v2 word count fix | `samples/reports/demo_v2_report.md` | ✅ 865 words |
| Report tests | `tests/test_report.py` | ✅ 28/28 |

### Report Components
- Deterministic result (all 6 hard rules)
- Semantic result (6 dimensions, injectable mock)
- Feedback (per-failure actionable suggestions)
- Version diff (added/removed/changed sections, fixed/remaining issues)
- `as_text()` human-readable for Demo/README
- `summary()` JSON-serialisable dict
- Disclaimer: no payment promise, no final-arbiter claim

### Demo Chain Verified
- v1 (154 words, factual errors) → det FAIL + sem FAIL → feedback generated
- v2 (865 words, corrected) → det PASS + sem PASS (mock) → no feedback needed
- diff: word_count_delta +711, fixed_issues include mechanism/factual_conflicts

### Test baseline: 278/278 passed, 2 skipped — `.venv/bin/python -m pytest tests/ -v`

## Phase 3 — CAW Integration Boundary Baseline ✅ COMPLETE

### Completed Steps
| Step | File | Status |
|------|------|--------|
| CAW boundary module | `src/pactbounty/caw/boundary.py` | ✅ |
| CAW package init | `src/pactbounty/caw/__init__.py` | ✅ |
| Boundary tests | `tests/test_caw_boundary.py` | ✅ 32/32 |

### Three Operating Modes
| Mode | Description |
|------|-------------|
| `REPLAY` | Load Phase 0 evidence JSON files (default, always offline) |
| `STUB` | In-memory test fixtures (unit tests) |
| `LIVE` | Read-only real CAW SDK (requires async context + API key) |

### Evidence Types Covered
- `WalletEvidence` — wallet_uuid, chain, balance, smoke_overall
- `PactEvidence` — pact_id, approval_id, initial/final status
- `TransferEvidence` — request_id, cobo_transaction_id, amount, sdk_call_status
- `TrackingEvidence` — tracking_status, transaction_hash, explorer_url
- `DenialEvidence` — negative_test_passed, denial_code, linked_tx_status
- `PactRevokeEvidence` — revoke_status, post_revoke_pact_status

### Security
- API key never printed or saved in any output
- `as_dict()` excludes `source` field, never includes raw key
- `BoundaryError` on missing/incomplete evidence — no silent pass

### Test baseline: 310/310 passed, 2 skipped — `.venv/bin/python -m pytest tests/ -v`

## Phase 3 — Fund-Side Local Baseline Closure ✅ COMPLETE

### Task 1: Local Business Policy Baseline ✅
| Step | File | Tests |
|------|------|-------|
| Policy engine | `src/pactbounty/policy.py` | 24/24 |

**8 checks:** acceptance_passed · human_confirmed · not_already_settled ·
amount_consistent · recipient_consistent · chain_token_consistent ·
caw_boundary_available · no_denial_risk

### Task 2: Settlement Idempotency Baseline ✅
| Step | File | Tests |
|------|------|-------|
| Settlement registry | `src/pactbounty/settlement.py` | 20/20 |

**Key rules:** DuplicateSettlementError on 2nd intent · SettlementBlockedError on confirmed re-settle ·
pending recovery · failed → manual_review · audit events on every state change

### Task 3: Fund-Side Replay Verification ✅
| Step | File | Tests |
|------|------|-------|
| Replay engine | `src/pactbounty/replay.py` | 22/22 |

**7 checks:** wallet_smoke · pact_active · transfer_ok · tracking_confirmed ·
denial_recorded · revoke_recorded · local_consistency
**authorization_mode = CAW_PACT** when Phase 0 pact was active

### Test baseline: 376/376 passed, 2 skipped — `.venv/bin/python -m pytest tests/ -v`

## Phase 4 — End-to-End Local Flow ✅ COMPLETE

### Task 1: Task Flow Orchestration Baseline ✅
| File | Tests |
|------|-------|
| `src/pactbounty/orchestrator.py` | 12/12 |

**Flow:** DRAFT→OPEN→IN_REVIEW(v1)→acceptance fail→feedback→OPEN→IN_REVIEW(v2)→acceptance pass→ACCEPTED→awaiting_human_approval  
**15 audit events** · Stops at human gate, never reaches SETTLED

### Task 2: Human Approval & Payment Proposal Baseline ✅
| File | Tests |
|------|-------|
| `src/pactbounty/approval.py` | 13/13 |

**Guards:** acceptance failed → raises · settled task → raises · no boundary → raises  
**Proposal starts human_confirmed=False** · disclaimer on every proposal

### Task 3: Settlement Flow & Recovery Baseline ✅
| File | Tests |
|------|-------|
| `src/pactbounty/settlement_flow.py` | 13/13 |

**Paths:** confirmed (receipt persisted) · failure (manual review) · duplicate_blocked (cross-session via stored receipt) · not_confirmed_blocked  
**Replay consistent** verified on every confirmed path

### Task 4: End-to-End CLI Demo ✅
| File | Exit Code |
|------|-----------|
| `scripts/demo.py` | **0** |

**Demo output:**
- v1 FAIL → 6 feedback items → v2 PASS
- Payment proposal generated (AWAITING HUMAN CONFIRMATION)
- Human confirmed (local simulation)
- Settlement confirmed: receipt tx_hash=0xdemo-...
- 15 audit events covering full lifecycle

### Test baseline: 411/411 passed, 2 skipped — `.venv/bin/python -m pytest tests/ -v`

## Phase 4 — Policy-to-Settlement Gate Hardening ✅ COMPLETE

### Fixes Applied
| Issue | Fix |
|-------|-----|
| `policy_allowed=False` (human_confirmed always False pre-proposal) | `policy_allowed=True` when all non-human checks pass; human_confirmed gate is separate |
| Settlement proceeds without re-checking policy post-confirmation | `run_settlement_flow()` re-runs full policy (incl. `human_confirmed=True`) before creating intent |
| Simulated tx hash shows real Etherscan URL | Explorer URL = `[local simulation]` for STUB; real URL only for REPLAY with Phase 0 hash |

### New Tests (4)
- `test_settlement_blocked_by_policy_when_task_settled` — SETTLED task → blocked_by_policy
- `test_simulated_receipt_has_no_real_explorer_url` — STUB → no etherscan.io URL
- `test_replay_mode_uses_real_explorer_url` — REPLAY → real etherscan.io URL
- `test_policy_allowed_not_blocked_in_proposal` — proposal shows policy_allowed=True

### Demo Output After Fix
```
Policy    : ALLOWED          ← was BLOCKED before fix
Explorer URL : [local simulation — not a real on-chain tx]  ← was fake etherscan URL
```

### Test baseline: 415/415 passed, 2 skipped — `.venv/bin/python -m pytest tests/ -v`

## Phase 5 — Streamlit Demo UI Baseline ✅ COMPLETE

### Task 1: Five-Page Streamlit UI ✅
| File | Pages |
|------|-------|
| `app.py` | 5 pages |

**Pages:**
1. Create Task — fixed demo task, run flow button
2. Submit Deliverable — v1 fail + feedback + v2 pass tabs + diff
3. Acceptance Report — full report text + step log
4. Policy & Approval — policy checks + human confirmation gate
5. Receipt & Audit — local simulated receipt + Phase 0 real evidence + audit log

**Key safety properties:**
- Policy gate before settlement (human_confirmed=True required)
- Local simulated receipt labeled `[local simulation — not a real on-chain tx]`
- Phase 0 real tx hash shown separately with clear distinction note
- No API key displayed anywhere
- Reset button clears all session state

**Launch command:** `.venv/bin/streamlit run app.py`

### Test baseline: 415/415 passed, 2 skipped — `.venv/bin/python -m pytest tests/ -v`

## Phase 5 — Demo Samples & Reference ✅ COMPLETE

### Task 2: Demo Samples & Reference Material ✅
| File | Status |
|------|--------|
| `samples/README.md` | ✅ Added — explains all samples, demo chain, reference |
| `demo_v1_report.md` | ✅ 154 words, factual errors → stable FAIL |
| `demo_v2_report.md` | ✅ 865 words, corrected → stable PASS |
| `reference_docs/restaking_brief.md` | ✅ Ground truth for semantic checker |

**Demo stability confirmed:** v1 FAIL (154w) → 6 feedback items → v2 PASS (865w)  
**No sensitive information in any sample file**

## Phase 5 — README & Security Boundary ✅ COMPLETE

### Task 3: README & Security Boundary Explanation ✅
**README.md** updated with:
- What the project does (5-step pipeline)
- Security boundaries table (real CAW = Phase 0 only, never in demo)
- Real CAW evidence vs local simulation distinction table
- Architecture module map
- Setup instructions
- CLI demo command + Streamlit launch command
- Test command + baseline
- Phase 0 evidence file listing
- "AI is NOT the final arbiter" statement

## Phase 5 — Final Demo Rehearsal & Evidence Archive ✅ COMPLETE

### Task 4: Final Demo Rehearsal & Evidence Archive ✅
| Item | Result |
|------|--------|
| `scripts/demo.py` | exit 0, 15 audit events |
| `app.py` (Streamlit) | syntax OK, all 5 pages |
| Full test suite | 415/415 passed, 2 skipped |
| `docs/demo_evidence_archive.md` | Real Phase 0 evidence + demo simulation distinction |

**Demo state flow:**
```
DRAFT→OPEN→IN_REVIEW(v1 FAIL)→feedback→OPEN→IN_REVIEW(v2 PASS)→ACCEPTED→
awaiting_human_approval→[confirm]→settlement confirmed (local sim)→receipt
```

**Evidence distinction:**
- Real: Phase 0 tx `0xb684d1...` on Sepolia (block 11007701) — committed in `phase0/results/`
- Simulated: Demo receipt `0xdemo-...` — labeled `[local simulation]` in UI and CLI

## Phase 5 — Streamlit Launch Smoke Hardening ✅ COMPLETE

### Fix Applied
| Problem | Fix |
|---------|-----|
| `ModuleNotFoundError: pactbounty` on streamlit launch | `pip install -e .` (editable install) |
| `pyproject.toml` used unsupported `setuptools.backends.legacy:build` | Changed to `setuptools.build_meta` |
| `app.py` used `sys.path.insert` hack | Removed — package now installed |
| `scripts/demo.py` used `sys.path.insert` hack | Removed — package now installed |

### New Smoke Tests (15)
`tests/test_smoke.py`:
- `pactbounty` importable without sys.path hack ✅
- All key modules importable ✅
- `app.py` has no `sys.path.insert` ✅
- `scripts/demo.py` has no `sys.path.insert` ✅
- All sample files and Phase 0 evidence present ✅
- `app.py` and `demo.py` syntax OK ✅
- `scripts/demo.py` exits 0 as subprocess ✅
- No API key in demo output ✅
- Simulated receipt has no real Etherscan URL ✅

### Streamlit Launch Verification
```bash
pip install -e .            # install pactbounty (one-time)
.venv/bin/streamlit run app.py  # launch from project root
# → http://localhost:8501
```
Import verified: `pactbounty` resolves via installed package, not sys.path hack.

### Test baseline: 430/430 passed, 2 skipped — `.venv/bin/python -m pytest tests/ -v`

## Judge-Ready Demo Package ✅ COMPLETE

### Documents Added
| File | Purpose |
|------|---------|
| `docs/demo-script.md` | 3-5 minute judge demo pitch (problem, flow, CAW evidence, safety boundary) |
| `docs/judge-run-checklist.md` | Step-by-step judge verification guide (tests, CLI, Streamlit, expected output) |
| `docs/evidence-index.md` | Central evidence index (real Phase 0 CAW, local simulation, test coverage, docs map) |
| `docs/handoff-context.md` | Next-session onboarding (commit table updated with code baseline vs handoff commit) |

### Final Verification
| Check | Result |
|-------|--------|
| Full test suite | 430/430 passed, 2 skipped ✅ |
| CLI demo | exit 0, DEMO COMPLETE, Explorer URL = [local simulation] ✅ |
| Streamlit smoke (`test_smoke.py`) | 15/15 ✅ |
| No API key in any output | ✅ |
| No real Etherscan URL in simulated receipt | ✅ |
| Real Phase 0 tx hash accessible | `0xb684d1...` in `phase0/results/transaction_tracking_positive.json` ✅ |
| No new CAW writes / Pact / transfer | ✅ |

### Test baseline: 430/430 passed, 2 skipped — `.venv/bin/python -m pytest tests/ -v`

## Optional Live LLM Semantic Verification ✅ COMPLETE

### Changes Applied
| File | Change |
|------|--------|
| `scripts/llm_smoke.py` | 新增：可选 live LLM smoke 脚本；无 key 时 skip + exit 0；有 key 时单维度验证 |
| `app.py` | Sidebar 显示语义验收模式（Mock 离线 / Live LLM） |
| `README.md` | 快速启动加第 5 步可选 LLM smoke 命令 |
| `docs/judge-run-checklist.md` | 加入第 5 步（可选）Live LLM smoke，含无 key / 有 key 预期输出 |
| `docs/demo-script.md` | 加入 LLM 接入说明段落（Mock/Live 两种模式，AI advisory 声明） |

### Verification
| Check | Result |
|-------|--------|
| 全量测试 | 430 passed, 2 skipped ✅ |
| app.py syntax | OK ✅ |
| llm_smoke.py syntax | OK ✅ |
| 无 key 时 llm_smoke | SKIPPED (exit 0) ✅ |
| 无 key 时 offline demo | 完全不受影响 ✅ |
| API key 不打印明文 | key 脱敏为 sk-t...alue 格式 ✅ |

### Test baseline: 430/430 passed, 2 skipped — `.venv/bin/python -m pytest tests/ -v`

### Changes Applied
| File | Change |
|------|--------|
| `app.py` | Streamlit 五页 UI 主要文案改为中文（标题、按钮、说明、状态提示） |
| `docs/demo-script.md` | 改写为中文演示讲稿，适合 3-5 分钟录屏，保留关键英文术语 |
| `docs/judge-run-checklist.md` | 改写为中文评委运行清单（5 步，含预期输出） |
| `docs/evidence-index.md` | 关键标题和说明补充中文，真实 CAW 与本地模拟区别加中文注释 |
| `README.md` | 增加中文快速启动入口（4 条命令） |

### Preserved
- 所有核心业务逻辑不变
- 关键英文术语保留：CAW、Policy、Receipt、Replay、STUB、local simulation
- 测试逻辑不变（smoke 测试不依赖 UI 文案）
- 安全边界说明完整保留（AI 非最终仲裁者、非 escrow、不自动放款）

### Test baseline: 430/430 passed, 2 skipped — `.venv/bin/python -m pytest tests/ -v`

## Judge-Facing CAW Story Dashboard ✅ COMPLETE

### Changes Applied
| File | Change |
|------|--------|
| `app.py` | 全面重写展示层：流程时间轴、卡片式布局、CAW Pact 证据卡片、双轨 Receipt、三段 Policy |
| `.streamlit/config.toml` | 浅色专业主题（base=light，primaryColor=#2563eb） |

### Key UI Features
- 全局流程时间轴（9 节点，绿/黄/红/蓝/紫颜色语义）
- Page 1：第一屏主张 tagline + 任务摘要卡 + CAW Pact 授权证据卡（Phase 0 REPLAY 数据）
- Page 2：v1/v2 对比卡片、版本历史、AI 反馈展开列表、diff 指标
- Page 3：双层验收对比（v1 红/v2 绿）、diff 横幅、完整报告文本
- Page 4：两层批准视觉区分、三段 Policy 分块、人工确认门控
- Page 5：本地模拟 Receipt（紫色区）vs Phase 0 真实 CAW 证据（蓝色区）双轨展示

### Safety Preserved
- local simulated receipt 明确标注（紫色区域，⚠️ not a real on-chain tx）
- Phase 0 真实证据独立展示（蓝色区域，明确标注 Phase 0 历史记录）
- 无 Authorize Pact 按钮，Page 1 按钮为"载入 Phase 0 Pact 证据"
- 每页 AI advisory disclaimer 保留

### Test baseline: 430/430 passed, 2 skipped — `.venv/bin/python -m pytest tests/ -v`

## Live CAW Business-Flow Settlement ✅ COMPLETE

### Architecture Changes
| File | Change |
|------|--------|
| `src/pactbounty/store.py` | 新增 `save_settlement_intent` / `load_settlement_intent`（结算前持久化幂等键） |
| `src/pactbounty/settlement.py` | 新增 `mark_policy_denied`、`recover_intent`；intent 在创建时持久化；新增 `denial_code/reason` 字段 |
| `src/pactbounty/caw/live_adapter.py` | 新增：Live CAW transfer adapter（certifi SSL、pact-scoped key 仅内存、policy denial 捕获） |
| `src/pactbounty/settlement_flow.py` | 新增 LIVE 路径（`enable_live_caw=True`）；STUB/REPLAY 路径不变 |
| `scripts/live_caw_smoke.py` | 新增：业务闭环 live smoke 脚本（REPLAY boundary 取真实 pact_id） |
| `phase0/results/business_flow_caw_settlement.json` | 新增：sanitized 业务闭环真实 CAW 结算证据 |

### Live CAW Evidence
- tx_hash: `0x94a3ab4cceba0740f93eb1fa3d3435352a96a4d147cfdbd91d135ef0caad8d1b`
- cobo_tx_id: `51c4ee4b-51c5-4a5f-8ac3-25dd39ac05a1`
- Explorer: https://sepolia.etherscan.io/tx/0x94a3ab4cceba0740f93eb1fa3d3435352a96a4d147cfdbd91d135ef0caad8d1b
- pact_id: `94981efb-5ab7-47e3-970b-a9177da3f534`
- amount: 0.001 SETH / Sepolia
- polling_attempts: 2
- no_api_key: true · no_pact_scoped_key: true

### Safety Properties Verified
- API key 不打印、不保存 ✅
- pact-scoped key 仅在内存 async context 中使用，用后立即 `del` ✅
- human_confirmed=True 前不调用真实 CAW transfer ✅
- policy_denied → mark_policy_denied，无 auto-retry ✅
- intent 在 CAW 调用前持久化（跨 session 恢复）✅
- cross-session idempotency via persisted intent + receipt ✅
- local simulation 默认路径完全不受影响 ✅

### Test baseline: 430/430 passed, 2 skipped — `.venv/bin/python -m pytest tests/ -v`

## Live CAW Settlement — Safety & Idempotency Hardening ✅ COMPLETE

### Changes Applied
| File | Change |
|------|--------|
| `scripts/live_caw_smoke.py` | 强制 `--live` 开关 + 确认短语（默认有 .env 也 skip）；持久化 data_dir；二次运行检测 query-only |
| `src/pactbounty/caw/live_adapter.py` | 新增 `query_live_transfer_status()`（query-only 恢复路径） |
| `src/pactbounty/settlement_flow.py` | pending 恢复路径改为 query-only（不再 fall through 到 execute_live_transfer）；提取 `_apply_live_result()` |
| `tests/test_live_settlement.py` | 新增 6 个 live 路径单元测试（全离线 mock） |
| `phase0/results/business_flow_caw_settlement.json` | 补齐 idempotency_key/request_id/cobo_transaction_id/status/safety_properties 字段结构 |

### Test Results
| Suite | Result |
|-------|--------|
| `tests/test_live_settlement.py` | 6/6 passed ✅ |
| Full suite | 436 passed, 2 skipped ✅ |

### Safety Verification (Unit Tests)
| Property | Test |
|----------|------|
| human_confirmed=False → no live call | `test_live_blocks_when_not_confirmed` ✅ |
| policy blocked → no live call | `test_live_blocked_by_policy_before_caw_call` ✅ |
| pending intent → query-only | `test_pending_intent_uses_query_only` ✅ |
| confirmed intent → duplicate_blocked | `test_confirmed_intent_is_duplicate_blocked` ✅ |
| policy_denied → no auto-retry | `test_policy_denied_no_auto_retry` ✅ |
| no duplicate submit | `test_no_duplicate_submit_on_second_call` ✅ |

### Default Behavior
```bash
python scripts/live_caw_smoke.py
# → SKIPPED — no real CAW transfer executed (even with .env key present)

python scripts/live_caw_smoke.py --live
# → requires typing confirmation phrase interactively
# → if pending intent exists: query-only, no new transfer_tokens call
```

### Test baseline: 436/436 passed, 2 skipped — `.venv/bin/python -m pytest tests/ -v`
