# PactBounty

**AI Agent 悬赏工作协议原型** — AI × Web3 Agentic Builders Hackathon，Cobo 赛道

> AI 验收交付物，人工确认放款，CAW Pact 约束资金边界。
> 流程：任务发布 → 交付物提交 → AI 验收 → 透明里程碑放款建议 → 人工确认 → 在 CAW Pact 权限边界内结算。

---

## Cobo 赛道对照

| Cobo 赛道要求 | PactBounty 实现 | 证据位置 |
|----------------|----------------|---------|
| Agent 执行资金操作 | Agent 通过 CAW Pact 作用域密钥提交转账，在 Pact 权限边界内执行 | `phase0/positive_policy_transfer.py`, `src/pactbounty/caw/live_adapter.py` |
| 资金操作通过 CAW | 所有转账均通过 `WalletAPIClient.transfer_tokens()`；owner 密钥只用于读取 Pact，实际转账用 Pact 作用域密钥提交 | `phase0/positive_policy_transfer.py` |
| 真实资金执行能力 | Phase 0 有真实 Sepolia 交易哈希：`0xb684d1...`，区块 11007701，可在 Etherscan 查询 | `phase0/results/transaction_tracking_positive.json` |
| CAW 权限控制 / 安全隔离 | Pact 设置 `max_amount=0.001 SETH`、`tx_count=1`；超额转账会收到 `TRANSFER_LIMIT_EXCEEDED`，已验证 | `phase0/results/negative_policy_transfer.json` |
| 完整资金流程 | 任务 → 验收 → 里程碑放款建议 → 人工确认 → 结算意图 → 转账 → 收据 → 审计日志 | `scripts/demo.py`, `scripts/live_caw_smoke.py` |
| 可运行演示 | Streamlit 五页界面 + 命令行演示；默认离线可复现，无需 API key | `app.py`, `scripts/demo.py` |
| 风险边界说明 | AI 只提供建议，不是最终仲裁；`human_confirmed` 门控；CAW Pact Policy 约束；Policy 拒绝后不自动重试 | `src/pactbounty/policy.py`, `docs/presentation-script.md` |

---

## 项目定位

PactBounty 是一个 **AI Agent 悬赏工作协议原型**，对应 Cobo 赛道的 **Trustless Agent Work Agreements** 方向。

核心设计原则：
- **AI 只提供建议**：AI 判断每条里程碑是否达标，生成修改反馈，但不直接决定放款金额
- **人工最终确认**：没有人工显式确认，系统不发起结算
- **CAW 约束边界**：CAW Pact Policy 限制 Agent 的资金操作范围，超出即拒绝

本项目是一个可运行原型，受 Trustless Agent Work Agreements 方向启发，不声称完整实现 ERC-8183，不是托管合约，不持有用户资金。

---

## 为什么 CAW 是核心，而不是普通钱包

普通钱包只能被动接受指令转账。**CAW 让你可以给 Agent 设定资金权限边界**：

- Agent 只能在 Pact 授权范围内操作（`max_amount=0.001 SETH`，`tx_count=1`）
- 超额转账会被 CAW Pact Policy 拒绝，返回 `TRANSFER_LIMIT_EXCEEDED`
- Agent 不能自行修改 Pact 权限——Pact 需要 owner 通过手机 App 审批
- Pact 作用域 API key 与 owner 密钥隔离，Agent 无法获取 owner 权限

这正是 Agentic Economy 的关键需求：Agent 能执行资金操作，但边界由人设定、由 CAW 执行。

---

## 项目做了什么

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

## 安全边界

> **AI 不是最终仲裁者。** 所有验收结果都是建议。付款必须经过人工显式确认，系统不会自主移动资金。

| 边界 | 说明 |
|----------|--------|
| 真实 CAW 操作 | Phase 0 与业务闭环真实连通性验证已在测试网完成 |
| 新建 Pact | **演示中不会发生**；演示只读取 Phase 0 REPLAY 证据 |
| 演示中的真实转账 | **不会发生**；演示结算是本地模拟，并有明确标注 |
| 结算收据 | **仅本地模拟**；收据标注为 `[local simulation]` |
| API key | **不会打印或保存明文**；所有输出均脱敏 |
| 托管资金 | **未实现**；PactBounty 不持有用户资金 |
| 自主付款 | **未实现**；任何时候都需要人工确认 |

### 真实 CAW 证据与本地模拟的区别

| 证据类型 | 来源 | 是否上链 |
|--------------|--------|-----------|
| Phase 0 交易哈希 `0xb684d1...` | 真实 Sepolia 测试网记录，见 `phase0/results/` | ✅ 是 |
| Phase 0 Pact `94981efb-...` | 真实 CAW Pact，经手机 App 审批 | ✅ 是 |
| 业务闭环真实连通性验证 | `phase0/results/business_flow_caw_settlement.json` | ✅ 是，Sepolia |
| 演示收据 `0xdemo-...` | 本地模拟，有明确标注 | ❌ 否 |

---

## 快速启动（中文）

> 无需 CAW API Key，无需 LLM Key，完全离线可运行。

```bash
# 1. 安装依赖（必须用 -e，否则包无法导入）
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"

# 2. 全量测试（期望：454 个通过，2 个跳过）
.venv/bin/python -m pytest tests/ -v

# 3. 命令行演示（期望：退出码 0，打印 DEMO COMPLETE）
.venv/bin/python scripts/demo.py

# 4. Streamlit 演示（浏览器打开 http://localhost:8501）
.venv/bin/streamlit run app.py

# 5. 可选：真实 LLM 语义连通性验证（支持 DeepSeek 或 OpenAI，无 key 时自动跳过）
.venv/bin/python scripts/llm_smoke.py
```

详细步骤见 [`docs/judge-run-checklist.md`](docs/judge-run-checklist.md)。

---

## 环境准备

**前置条件：** Python 3.11+，macOS/Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

如果要运行真实 CAW 脚本，可以复制 `.env.example` 为 `.env`。普通演示不需要 `.env`：

```bash
cp .env.example .env
# 如果运行 Phase 0 脚本，再填写 AGENT_WALLET_API_KEY 等配置
```

## 运行演示

### 命令行演示（无界面，完全离线）

```bash
.venv/bin/python scripts/demo.py
```

输出流程：v1 不通过 → 6 条修改反馈 → v2 通过 → 里程碑放款建议 → 人工确认（本地模拟）→ 本地结算 → 收据 → 15 条审计事件。

期望退出码为 0。不会执行真实 CAW 写操作，不需要 API key。

### Streamlit 演示（五页界面）

```bash
.venv/bin/streamlit run app.py
```

在浏览器打开 [http://localhost:8501](http://localhost:8501)。

页面：
1. **创建任务 / Pact 证据** — 任务详情 + Phase 0 真实 Pact 证据
2. **提交交付物** — v1 不通过 + AI 反馈 + v2 通过 + 差异分析
3. **验收报告** — 完整验收报告 + 流程记录
4. **Policy 与审批** — 里程碑放款拆解 + Policy 检查 + 人工确认
5. **Receipt 与审计** — 本地模拟收据 + Phase 0 真实 CAW 证据 + 审计日志

## 运行测试

所有测试默认离线运行；不会调用 CAW API，不会转账，不会创建 Pact：

```bash
.venv/bin/python -m pytest tests/ -v
```

当前基线：**454 个通过，2 个跳过**。两个跳过项是 LLM 集成测试；未设置 `DEEPSEEK_API_KEY` 或 `OPENAI_API_KEY` 时会自动跳过。

## Phase 0 证据

真实 CAW 测试网验证结果位于 `phase0/results/`：

| 文件 | 说明 |
|------|-------------|
| `read_only_smoke.json` | 钱包处于 active 状态，SETH 余额为 0.02 |
| `pact_approval_check.json` | Pact 已创建，并通过手机 App 审批 |
| `positive_policy_transfer.json` | 边界内转账已提交，Cobo transaction 已返回 |
| `transaction_tracking_positive.json` | Sepolia 链上确认，包含真实交易哈希 |
| `negative_policy_transfer.json` | 超额转账被拒绝，返回 `TRANSFER_LIMIT_EXCEEDED` |
| `phase0_summary.json` | Phase 0 汇总，`phase0_conclusion=PASS` |
| `business_flow_caw_settlement.json` | 业务闭环真实连通性验证：通过 CAW 完成真实测试网结算 |
| `llm_smoke_evidence.json` | DeepSeek 真实 LLM 连通性验证：`mechanism_explanation` 通过，score=0.95 |

```bash
.venv/bin/python -m pytest tests/test_phase0_evidence.py -v
```

## 架构

```
src/pactbounty/
├── config.py           # 配置读取与密钥脱敏
├── models.py           # 数据模型（BountyTask、Submission 等）
├── store.py            # 文件持久化
├── acceptance/         # 确定性验收、语义验收、反馈、差异分析、报告
├── caw/                # CAW 边界（REPLAY/STUB/LIVE 模式）与 live_adapter
├── quality.py          # 基于公开里程碑规则的放款计算
├── policy.py           # 付款前 Policy 检查（8 项）
├── settlement.py       # 结算幂等注册表
├── settlement_flow.py  # 人工确认后的结算流程
├── orchestrator.py     # 任务流程编排
├── approval.py         # 付款建议生成
└── replay.py           # Phase 0 证据回放
```

## 项目计划

完整阶段拆解见 `docs/project-plan.md`。
