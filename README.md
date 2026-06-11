# PactBounty

**AI Agent 悬赏工作协议原型** — AI x Web3 Agentic Builders Hackathon, Cobo Track

> AI 验收交付物，人工确认放款，CAW Pact 约束资金边界。
> Agentic work agreement prototype: task posting → delivery → AI acceptance → transparent milestone payout → human confirmation → settlement within CAW Pact bounds.

---

## Cobo Track 对照

| Cobo Track 要求 | PactBounty 实现 | 证据位置 |
|----------------|----------------|---------|
| Agent 执行资金操作 | Agent 通过 CAW Pact scoped key 提交 transfer，在 Pact 权限边界内执行 | `phase0/positive_policy_transfer.py`, `src/pactbounty/caw/live_adapter.py` |
| 资金操作通过 CAW | 所有转账均通过 `WalletAPIClient.transfer_tokens()`，owner key 获取 pact-scoped key，用 pact-scoped key 提交 | `phase0/positive_policy_transfer.py` |
| 真实资金执行能力 | Phase 0 真实 Sepolia tx hash: `0xb684d1...`，block 11007701，Etherscan 可查 | `phase0/results/transaction_tracking_positive.json` |
| CAW 权限控制 / 安全隔离 | Pact 设定 max_amount=0.001 SETH, tx_count=1；超额转账收到 `TRANSFER_LIMIT_EXCEEDED`，已验证 | `phase0/results/negative_policy_transfer.json` |
| 完整资金流程 | task → acceptance → milestone payout proposal → human confirm → settlement intent → transfer → receipt → audit log | `scripts/demo.py`, `scripts/live_caw_smoke.py` |
| 可运行 Demo | Streamlit 5 页 UI + CLI demo，全离线可复现，无需 API key | `app.py`, `scripts/demo.py` |
| 风险边界说明 | AI advisory（非最终仲裁）；human_confirmed 门控；CAW Pact Policy 约束；Policy Denial 不自动重试 | `src/pactbounty/policy.py`, `docs/presentation-script.md` |

---

## 项目定位

PactBounty 是一个 **Agentic Work Agreement 原型**，对应 Cobo Track 的 Trustless Agent Work Agreements 方向。

核心设计原则：
- **AI advisory**：AI 判断每条里程碑是否达标，生成修改反馈，但不直接决定放款金额
- **Human confirmed**：没有人工显式确认，系统不发起结算
- **CAW bounded**：CAW Pact Policy 限制 Agent 的资金操作范围，超出即拒绝

本项目是一个可运行原型，受 Trustless Agent Work Agreements 方向启发，不声称完整实现 ERC-8183，不是 escrow，不持有用户资金。

---

## 为什么 CAW 是核心，而不是普通钱包

普通钱包只能被动接受指令转账。**CAW 让你可以给 Agent 设定资金权限边界**：

- Agent 只能在 Pact 授权范围内操作（max_amount=0.001 SETH, tx_count=1）
- 超额 transfer 被 CAW Pact Policy 拒绝，返回 `TRANSFER_LIMIT_EXCEEDED`
- Agent 不能自行修改 Pact 权限——Pact 需要 owner 通过手机 App 审批
- pact-scoped API key 与 owner key 隔离，Agent 无法获取 owner 权限

这正是 Agentic Economy 的关键需求：Agent 能执行资金操作，但边界由人设定、由 CAW 执行。

---

## What This Project Does

```
任务发布 → 接单方提交交付物 → AI 验收（确定性规则 + 语义判断）
    → 未通过：AI 生成修改反馈 → 接单方修订 → 重新验收
    → 通过：透明里程碑放款建议（公开规则计算，非 AI 直接定价）
    → 人工确认 → Policy 检查（8 项）
    → CAW Pact 权限边界内结算 → Receipt + 审计日志
```

里程碑放款规则（权重总和 = 1.0）：

| 里程碑 | 权重 | 判断方式 |
|--------|------|---------|
| 基础交付达标 | 60% | 确定性规则（字数、章节、引用等），代码算，非 LLM |
| 机制说明达标 | 10% | LLM 语义判断，理由可见 |
| 协议比较达标 | 10% | LLM 语义判断，理由可见 |
| 风险分析达标 | 10% | LLM 语义判断，理由可见 |
| 无事实冲突 | 10% | LLM 语义判断，理由可见 |

---

## Security Boundaries

> **AI is NOT the final arbiter.** All acceptance results are advisory. Payment requires explicit human confirmation. The system never autonomously moves funds.

| Boundary | Detail |
|----------|--------|
| Real CAW operations | Phase 0 + business-flow live smoke — one-time testnet verification |
| New Pact creation | **Never in demo** — demo uses Phase 0 REPLAY evidence only |
| Real transfer in demo | **Never** — demo settlement is local simulation, clearly labeled |
| Settlement | **Local simulation only** — receipts are labeled `[local simulation]` |
| API keys | **Never printed or saved** — redacted in all outputs |
| Escrow | **Not implemented** — PactBounty does not hold user funds |
| Autonomous payment | **Not implemented** — human confirmation required at all times |

### Real CAW Evidence vs Local Simulation

| Evidence Type | Source | On-chain? |
|--------------|--------|-----------|
| Phase 0 tx hash `0xb684d1...` | Real Sepolia testnet (see `phase0/results/`) | ✅ Yes |
| Phase 0 Pact `94981efb-...` | Real CAW Pact, approved via mobile app | ✅ Yes |
| Business-flow live smoke | `phase0/results/business_flow_caw_settlement.json` | ✅ Yes (Sepolia) |
| Demo receipt `0xdemo-...` | Local simulation, clearly labeled | ❌ No |

---

## 快速启动（中文）

> 无需 CAW API Key，无需 LLM Key，完全离线可运行。

```bash
# 1. 安装依赖（必须用 -e，否则包无法导入）
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"

# 2. 全量测试（期望：454 passed, 2 skipped）
.venv/bin/python -m pytest tests/ -v

# 3. CLI demo（期望：exit 0，打印 DEMO COMPLETE）
.venv/bin/python scripts/demo.py

# 4. Streamlit demo（浏览器打开 http://localhost:8501）
.venv/bin/streamlit run app.py

# 5. 可选：Live LLM semantic smoke（支持 DeepSeek 或 OpenAI，无 key 自动 skip）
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

Output: v1 FAIL → 6 feedback items → v2 PASS → milestone payout proposal → human confirmation (simulated) → local settlement → receipt → 15 audit events.

Exit code 0. No real CAW writes. No API key required.

### Streamlit demo (5-page UI)

```bash
.venv/bin/streamlit run app.py
```

Open [http://localhost:8501](http://localhost:8501) in your browser.

Pages:
1. **创建任务 / Pact 证据** — task details + Phase 0 real Pact evidence
2. **提交交付物** — v1 fail + AI feedback + v2 pass + diff
3. **验收报告** — full acceptance report + step log
4. **Policy 与审批** — milestone payout breakdown + policy checks + human confirmation
5. **Receipt 与审计** — local simulated receipt + Phase 0 real CAW evidence + audit log

## Running Tests

All tests are offline — no CAW API calls, no transfers, no Pact operations:

```bash
.venv/bin/python -m pytest tests/ -v
```

Current baseline: **454 passed, 2 skipped** (2 skipped = LLM integration tests, auto-skipped when neither `DEEPSEEK_API_KEY` nor `OPENAI_API_KEY` is set).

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
| `business_flow_caw_settlement.json` | Business-flow live smoke: real settlement via CAW |
| `llm_smoke_evidence.json` | DeepSeek live LLM smoke: mechanism_explanation passed, score=0.95 |

```bash
.venv/bin/python -m pytest tests/test_phase0_evidence.py -v
```

## Architecture

```
src/pactbounty/
├── config.py           # Config loading, secret redaction
├── models.py           # Data contracts (BountyTask, Submission, etc.)
├── store.py            # File-based persistence
├── acceptance/         # det + semantic + feedback + diff + report
├── caw/                # CAW boundary (REPLAY/STUB/LIVE modes) + live_adapter
├── quality.py          # Milestone-based payout computation (transparent rules)
├── policy.py           # Pre-payment policy checks (8 checks)
├── settlement.py       # Settlement idempotency registry
├── settlement_flow.py  # Post-confirmation settlement flow
├── orchestrator.py     # Task flow orchestration
├── approval.py         # Payment proposal generation
└── replay.py           # Phase 0 evidence replay
```

## Project Plan

See `docs/project-plan.md` for the full phase breakdown (P0–P5).
