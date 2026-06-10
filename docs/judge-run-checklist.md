# PactBounty — 评委运行清单

> 按以下步骤从零验证 PactBounty。
> 无需 CAW API Key。无需 LLM Key。完全离线可运行。

---

## 前提条件

- Python 3.11+
- macOS / Linux（zsh 或 bash）
- 约 2 分钟

---

## 第 1 步 — 安装依赖

```bash
cd /path/to/PactBounty
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

**预期：** 无报错，`pactbounty` 包已安装（必须用 `-e`，否则包无法导入）。

---

## 第 2 步 — 运行全量测试

```bash
.venv/bin/python -m pytest tests/ -v
```

**预期输出：**
```
437 passed, 2 skipped
```

2 个 skipped 测试是 LLM 集成测试，需要 `DEEPSEEK_API_KEY` 或 `OPENAI_API_KEY` 才能运行，不影响 demo。其余 437 个测试完全离线。

**测试覆盖范围：**
- Phase 0 证据文件完整性（7 个 JSON 文件）
- 数据模型与状态机转换
- 确定性验收引擎（6 条规则）
- 语义验收引擎（6 个维度，使用 MockLLM 离线运行）
- 反馈生成（12 种失败模式）
- v1/v2 差异分析引擎
- 综合验收报告
- CAW Boundary（REPLAY/STUB 模式）
- Policy 门控（8 项检查）
- 结算幂等性（跨 session 防重复）
- Phase 0 Replay 验证
- 端到端编排流程
- 付款建议生成
- 含 Policy 重检的结算流程
- Streamlit/CLI 启动 smoke（子进程运行 demo，验证无 API Key 输出、无伪造 Etherscan URL）

---

## 第 3 步 — 运行 CLI Demo

```bash
.venv/bin/python scripts/demo.py
```

**预期关键输出：**
```
v1 acceptance  : FAIL
v2 acceptance  : PASS
Flow state     : awaiting_human_approval
Settlement     : confirmed
Receipt        : present
Audit events   : 15
Explorer URL   : [local simulation — not a real on-chain tx]
[DEMO COMPLETE]
No real CAW writes | No new Pact | No real transfer | No API key printed
```

**退出码：** 0

---

## 第 4 步 — 运行 Streamlit Demo

```bash
.venv/bin/streamlit run app.py
```

浏览器打开 **http://localhost:8501**。

**五页验证要点：**

| 页面 | 验证内容 |
|------|---------|
| 1. 创建任务 | 任务详情显示；点击"▶ 运行完整演示流程" |
| 2. 提交交付物 | v1 未通过（154字）+ 6 条反馈；v2 已通过（865字）+ 差异分析 |
| 3. 验收报告 | 完整报告文本；步骤日志含 ✅/❌ |
| 4. Policy 与审批 | 8 项 Policy 检查全部 ✅；点击"确认付款" |
| 5. Receipt 与审计 | 本地模拟 Receipt 有明确标注；Phase 0 真实 tx hash 单独展示；15 条审计事件 |

**第 5 页重点核查：**
- Receipt tx hash 以 `0xdemo-` 开头，标注为 local simulation
- Phase 0 真实 tx hash：`0xb684d10629d78b413c7eeeb79f1661dd9ab6504c1567a07e068bbdad08abf9fe`
- 区分说明："Phase 0 tx hash above is a real Sepolia testnet transaction. The receipt above is a local simulation..."

---

## 第 5 步（可选）— Live LLM 语义验收 Smoke

> 支持 DeepSeek 和 OpenAI。优先级：DEEPSEEK_API_KEY > OPENAI_API_KEY > 自动 skip。
> 无任何 LLM key 时自动 skip，不影响离线 demo。

```bash
.venv/bin/python scripts/llm_smoke.py
```

**无 key 时预期输出：**
```
No LLM API key found (DEEPSEEK_API_KEY or OPENAI_API_KEY).
Demo runs fully offline without any key.
[SKIPPED — expected, not a failure]
```

**有 key 时预期输出（以 DeepSeek 为例）：**
```
Provider    : deepseek
Model       : deepseek-chat
API base    : https://api.deepseek.com
API key     : sk-t...alue
Dimension   : mechanism_explanation
Passed      : True
Score       : 0.9xx
[LIVE LLM SMOKE PASSED]
Note: AI acceptance is advisory, not final arbiter.
```

退出码：0（无论 skipped 还是 passed）

**重要说明：**
- Semantic checker 支持 DeepSeek / OpenAI live LLM 和 Mock（离线）三种模式
- 无 key 时全部 demo 和测试仍完整运行（mock 模式）
- DeepSeek 优先：设置 `DEEPSEEK_API_KEY` 即可，无需额外配置
- AI 验收结果始终是 advisory，不是最终仲裁者

---

## 第 5 步 — 核查 Phase 0 真实 CAW 证据

以下文件包含 CAW 集成测试的真实链上记录（只读，不重新执行）：

```
phase0/results/read_only_smoke.json              — 钱包状态、SETH 余额
phase0/results/pact_approval_check.json          — 真实 Pact，通过手机 App 审批
phase0/results/positive_policy_transfer.json     — 真实 SETH 转账，通过 CAW Policy
phase0/results/transaction_tracking_positive.json — 真实 tx hash，block 11007701
phase0/results/negative_policy_transfer.json     — Policy 拒绝（TRANSFER_LIMIT_EXCEEDED）
phase0/results/phase0_summary.json               — 5 个步骤汇总
phase0/results/phase0_summary.md                 — 可读版摘要
```

真实 tx hash：
```
0xb684d10629d78b413c7eeeb79f1661dd9ab6504c1567a07e068bbdad08abf9fe
```

Sepolia Etherscan：
```
https://sepolia.etherscan.io/tx/0xb684d10629d78b413c7eeeb79f1661dd9ab6504c1567a07e068bbdad08abf9fe
```

---

## 你不会看到的内容

- 任何输出中不会出现 API Key（`caw_` 前缀的 token 永远不会打印）
- Demo Receipt 中不会出现真实 Etherscan URL（仅 Phase 0 真实证据区域显示）
- 没有人工确认就不会自动付款
- 不会创建新 Pact
- 不会执行真实转账

---

## 常见问题排查

| 现象 | 解决方法 |
|------|---------|
| `ModuleNotFoundError: pactbounty` | 执行 `pip install -e ".[dev]"` |
| Streamlit 找不到 | 执行 `pip install -e ".[dev]"` |
| 8501 端口被占用 | `pkill -f streamlit` 后重试 |
| 2 个测试 skipped | 正常 — 需要 `OPENAI_API_KEY` 才能运行 |
