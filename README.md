# PactBounty

AI-assisted bounty settlement workflow — AI x Web3 Agentic Builders Hackathon, Cobo track.

## What This Project Does

PactBounty demonstrates an AI-assisted pipeline for verifying and settling bounty tasks using
[Cobo Agentic Wallet (CAW)](https://www.cobo.com/post/cobo-agentic-wallet). The system:

1. **Accepts** a research report submission using deterministic rules + LLM-assisted semantic checks
2. **Generates revision feedback** when a submission fails
3. **Tracks version improvements** (v1 → v2 diff)
4. **Generates a payment proposal** for human review
5. **Requires explicit human confirmation** before any settlement action
6. **Records local settlement evidence** with audit log

## Security Boundaries

> **AI is NOT the final arbiter.** All acceptance results are advisory. Payment requires explicit
> human confirmation. The system never autonomously moves funds.

| Boundary | Detail |
|----------|--------|
| Real CAW operations | **Phase 0 only** — one-time testnet verification (see `phase0/`) |
| New Pact creation | **Never in demo** — no new Pact is created during demo runs |
| Real transfer | **Never in demo** — no real transfer is initiated during demo runs |
| Settlement | **Local simulation only** — demo receipts are clearly labeled |
| API keys | **Never printed or saved** — redacted in all outputs |
| Escrow | **Not implemented** — PactBounty is not an escrow service |
| Autonomous payment | **Not implemented** — human confirmation required at all times |

### Real CAW Evidence vs Local Simulation

| Evidence Type | Source | On-chain? |
|--------------|--------|-----------|
| Phase 0 tx hash `0xb684d1...` | Real Sepolia testnet (see `phase0/results/`) | ✅ Yes |
| Phase 0 Pact `94981efb-...` | Real CAW Pact, approved via mobile app | ✅ Yes |
| Demo receipt `0xdemo-local-simulated-tx` | Local simulation, clearly labeled | ❌ No |
| Demo explorer URL | `[local simulation — not a real on-chain tx]` | ❌ No |

## Architecture

Architecture is frozen at `docs/architecture-v3.2.docx`. See `PROJECT_SUMMARY.md` for module map.

```
src/pactbounty/
├── config.py           # Config loading, secret redaction
├── models.py           # Data contracts (BountyTask, Submission, etc.)
├── store.py            # File-based persistence
├── acceptance/         # det + semantic + feedback + diff + report
├── caw/                # CAW boundary (REPLAY/STUB/LIVE modes)
├── policy.py           # Pre-payment policy checks
├── settlement.py       # Settlement idempotency registry
├── settlement_flow.py  # Post-confirmation settlement flow
├── orchestrator.py     # Task flow orchestration
├── approval.py         # Payment proposal generation
└── replay.py           # Phase 0 evidence replay
```

## 快速启动（中文）

> 无需 CAW API Key，无需 LLM Key，完全离线可运行。

```bash
# 1. 安装依赖（必须用 -e，否则包无法导入）
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"

# 2. 全量测试（期望：437 passed, 2 skipped）
.venv/bin/python -m pytest tests/ -v

# 3. CLI demo（期望：exit 0，打印 DEMO COMPLETE）
.venv/bin/python scripts/demo.py

# 4. Streamlit demo（浏览器打开 http://localhost:8501）
.venv/bin/streamlit run app.py

# 5. 可选：Live LLM semantic smoke（支持 DeepSeek 或 OpenAI，无 key 自动 skip）
#    DeepSeek 优先：设置 DEEPSEEK_API_KEY；备选：设置 OPENAI_API_KEY
.venv/bin/python scripts/llm_smoke.py
```

详细步骤见 [`docs/judge-run-checklist.md`](docs/judge-run-checklist.md)。

---

## Setup

**Prerequisites:** Python 3.11+, macOS/Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

Copy `.env.example` to `.env` (only needed for live CAW calls — not required for demo):

```bash
cp .env.example .env
# fill in AGENT_WALLET_API_KEY etc. if running Phase 0 scripts
```

## Running the Demo

### Command-line demo (no UI, fully offline)

```bash
.venv/bin/python scripts/demo.py
```

Output: v1 FAIL → 6 feedback items → v2 PASS → payment proposal → human confirmation
(simulated) → local settlement → receipt → 15 audit events.

Exit code 0. No real CAW writes. No API key required.

### Streamlit demo (5-page UI)

```bash
.venv/bin/streamlit run app.py
```

Open [http://localhost:8501](http://localhost:8501) in your browser.

Pages:
1. **Create Task** — view demo task, click "Run Full Demo Flow"
2. **Submit Deliverable** — v1 fail + feedback + v2 pass + diff
3. **Acceptance Report** — full acceptance report text + step log
4. **Policy & Approval** — policy checks + human confirmation button
5. **Receipt & Audit** — local simulated receipt + Phase 0 real evidence + audit log

## Running Tests

All tests are offline — no CAW API calls, no transfers, no Pact operations:

```bash
.venv/bin/python -m pytest tests/ -v
```

Current baseline: **437 passed, 2 skipped** (2 skipped = LLM integration tests,
auto-skipped when neither `DEEPSEEK_API_KEY` nor `OPENAI_API_KEY` is set).

## Phase 0 Evidence

Real CAW testnet verification results are in `phase0/results/`:

| File | Description |
|------|-------------|
| `read_only_smoke.json` | Wallet active, SETH balance 0.02 |
| `pact_approval_check.json` | Pact created, approved via mobile app |
| `positive_policy_transfer.json` | Transfer executed, cobo_tx confirmed |
| `transaction_tracking_positive.json` | On-chain confirmation, tx hash on Sepolia |
| `negative_policy_transfer.json` | Over-limit transfer denied (`TRANSFER_LIMIT_EXCEEDED`) |
| `phase0_summary.json` | Consolidated summary, phase0_conclusion=PASS |

Verify Phase 0 evidence integrity:
```bash
.venv/bin/python -m pytest tests/test_phase0_evidence.py -v
```

## Project Plan

See `docs/project-plan.md` for the full phase breakdown (P0–P5).
