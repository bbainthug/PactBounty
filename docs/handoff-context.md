# PactBounty — Handoff Context

> 本文档供下一轮 Claude Code / Codex 接手使用。
> 只读本文档 + README.md + PROGRESS.md 即可继续开发。

---

## 1. 项目定位

PactBounty 是一个 AI 辅助悬赏结算工作流演示，面向 AI x Web3 Agentic Builders Hackathon Cobo 赛道。

**Demo 想证明的核心命题：**
AI 可以验收研究报告、生成可执行反馈、追踪版本改进、生成付款建议；
但 AI 不是最终仲裁者，付款需要人工确认，系统不自动放款，不是 escrow。

**四个角色边界：**

| 角色 | 职责 | 限制 |
|------|------|------|
| AI | 验收判断 + 反馈生成（advisory，非最终） | 不能单独触发付款 |
| 人工确认 | 付款前必须显式确认 | 没有 human_confirmed=True 不创建结算意图 |
| CAW | Phase 0 真实 Sepolia 测试网验证（历史证据） | Demo 路径不调用 CAW 写操作 |
| 资金流 | Demo 中全部是本地模拟 | Receipt 有明确 [local simulation] 标注 |

---

## 2. 当前阶段状态

| Phase | 状态 | 关键证据文件 |
|-------|------|-------------|
| Phase 0 — CAW SDK 验证 | ✅ | `phase0/results/*.json`（7个，含真实 tx hash） |
| Phase 1 — 工程骨架 + 数据契约 | ✅ | `src/pactbounty/config.py`, `models.py`, `store.py` |
| Phase 2 — 完整验收引擎 | ✅ | `src/pactbounty/acceptance/*`（5个模块） |
| Phase 3 — CAW 边界 + 资金侧 | ✅ | `caw/boundary.py`, `policy.py`, `settlement.py`, `replay.py` |
| Phase 4 — 端到端流程 | ✅ | `orchestrator.py`, `approval.py`, `settlement_flow.py`, `scripts/demo.py` |
| Phase 5 — Streamlit Demo UI | ✅ | `app.py`, `tests/test_smoke.py` |

**测试基线：437/437 passed, 2 skipped**（2 skipped = LLM 集成测试，无需 key，支持 DeepSeek 或 OpenAI）

**Commits（按时间倒序）：**

| Hash | 内容 |
|------|------|
| `65483c9` | feat: DeepSeek LLM support（当前 HEAD） |
| `edf82d5` | fix: evidence fallback in live_caw_smoke |
| `758dd3c` | fix: harden live CAW safety |
| `f1f8981` | feat: live CAW business-flow settlement |
| `2045f6c` | fix: Phase 5 Streamlit launch smoke hardening（代码功能基线） |

---

## 3. 真实 CAW 与本地模拟边界

### 真实 CAW（Phase 0，Sepolia testnet，历史验证，不重复执行）

- wallet_uuid: `24050370-522e-497b-9ef1-8dc72ebf3349`
- pact_id: `94981efb-5ab7-47e3-970b-a9177da3f534`
- ETH address: `0x95484b476b20909a4cd7f1dd0e6d18fc888d1cd5`
- 真实 tx hash: `0xb684d10629d78b413c7eeeb79f1661dd9ab6504c1567a07e068bbdad08abf9fe`
- 真实 explorer: `https://sepolia.etherscan.io/tx/0xb684d1...`（block 11007701）
- 证据文件: `phase0/results/`（7个 JSON，已提交，不重新执行）

### 本地模拟（Phase 3/4/5 demo 路径）

| 模式 | 描述 |
|------|------|
| REPLAY | 读取 Phase 0 证据 JSON 文件（只读，无网络调用） |
| STUB | 内存中固定数据（单元测试默认模式） |
| LIVE | 只读真实 CAW SDK（需 async + API key，不在 demo 路径中） |

- Demo receipt tx hash: `0xdemo-...` 标注为 `[local simulation — not a real on-chain tx]`
- Demo 不调用 CAW 写操作，不创建新 Pact，不转账

---

## 4. 运行方式

### 安装依赖（一次性，必须用 -e）

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"   # -e 是必须的，否则 pactbounty 包无法导入
```

### 全量测试（离线，无需 CAW key 或 OpenAI key）

```bash
.venv/bin/python -m pytest tests/ -v
# 期望结果：437 passed, 2 skipped
```

### CLI demo（离线，无需任何 API key）

```bash
.venv/bin/python scripts/demo.py
# 期望结果：exit 0，打印 DEMO COMPLETE
```

### Streamlit demo（离线，无需任何 API key）

```bash
.venv/bin/streamlit run app.py
# 访问 http://localhost:8501
```

### Phase 0 历史验证脚本（不在常规 demo 路径中）

```bash
# 仅用于复现 Phase 0，需要 .env 中的 AGENT_WALLET_API_KEY
# 不是 demo 的一部分，不要在 demo 演示中执行
.venv/bin/python3 phase0/phase0_smoke.py
```

---

## 5. 关键文件地图

### src/pactbounty/

| 文件 | 职责 |
|------|------|
| `config.py` | 配置读取、密钥脱敏（redact_secret 格式：`sk-t...alue`） |
| `models.py` | 数据契约（Pydantic）、BountyStatus 状态机、ALLOWED_TRANSITIONS |
| `store.py` | 文件持久化 CRUD，幂等保护，AuditEvent JSONL |
| `acceptance/deterministic.py` | 6 条硬性规则验收（word_count, required_sections 等） |
| `acceptance/semantic.py` | 6 维度语义验收（LLM 可注入，MockLLMClient 离线可用） |
| `acceptance/feedback.py` | 反馈生成（模板 + 可选 LLM 增强） |
| `acceptance/diff.py` | v1/v2 版本差异（Jaccard 相似度，Δ词数，fixed/remaining issues） |
| `acceptance/report.py` | 综合验收报告（det + sem + feedback + diff，含 disclaimer） |
| `caw/boundary.py` | CAW 边界（REPLAY/STUB/LIVE 三模式，API key 不出现在输出中） |
| `policy.py` | 付款前 8 项检查（policy_allowed=True 表示非人工检查均通过） |
| `settlement.py` | 结算幂等注册表（跨 session 幂等，基于持久化 receipt） |
| `settlement_flow.py` | 确认后结算流程（需 human_confirmed=True，重新运行 policy） |
| `orchestrator.py` | 任务流程编排（固定 demo 流程，止于 awaiting_human_approval） |
| `approval.py` | 付款建议生成（human_confirmed 起始为 False，含 disclaimer） |
| `replay.py` | Phase 0 证据回放验证（7 项检查，authorization_mode=CAW_PACT） |

### tests/

| 文件 | 覆盖 |
|------|------|
| `test_phase0_*.py` | Phase 0 证据完整性 |
| `test_config.py`, `test_models.py`, `test_store.py` | 基础能力 |
| `test_deterministic.py` ~ `test_report.py` | 验收引擎 |
| `test_caw_boundary.py`, `test_policy.py`, `test_settlement.py`, `test_replay.py` | 资金侧 |
| `test_orchestrator.py`, `test_approval.py`, `test_settlement_flow.py` | Phase 4 流程 |
| `test_smoke.py` | Streamlit/CLI 启动验证（15 项，含 subprocess 运行 demo） |

### 其他目录

| 路径 | 内容 |
|------|------|
| `samples/reports/` | 10 个报告样本（demo_v1/v2, fail_*, pass_*, semantic_*） |
| `reference_docs/restaking_brief.md` | 语义验收基准事实（EigenLayer/Symbiotic/Karak/Babylon） |
| `phase0/results/` | 7 个 Phase 0 真实 CAW 证据 JSON（不重新执行） |
| `docs/project-plan.md` | 完整 Phase 任务分解与验收标准 |
| `docs/demo_evidence_archive.md` | 真实 CAW 证据 vs 本地模拟证据对照表 |
| `docs/architecture-v3.2.docx` | 架构文档（冻结） |
| `README.md` | 完整运行指南 + 安全边界说明 |
| `PROGRESS.md` | 各 Phase 完成记录与测试基线 |
| `PROJECT_SUMMARY.md` | 架构快照和关键标识符 |
| `app.py` | Streamlit 五页 demo UI |
| `scripts/demo.py` | CLI 端到端 demo |
| `pyproject.toml` | 依赖声明（build-backend: setuptools.build_meta） |

---

## 6. 安全与验收规则

- **API key 不得打印或保存**：redact_secret() 脱敏为 `sk-t...alue` 格式；任何输出中不得出现 `caw_` 前缀的 token
- **AI 不是最终仲裁者**：每份报告和付款建议都必须包含 disclaimer
- **PactBounty 不是 escrow**：不持有资金，不自动放款
- **Demo 不自动放款**：human_confirmed=True 前不创建结算意图；settlement_flow 在创建 intent 前重新运行完整 policy 检查
- **不把 local simulated receipt 描述为真实链上交易**：explorer_url 对 STUB 模式固定为 `[local simulation — not a real on-chain tx]`
- **每个后续任务必须给最小可验证证明**：命令 + 退出码 + 测试数量 + 证据文件 + commit hash
- **后续任务颗粒度保持中级**（1-3 小时），不要过度拆小

---

## 7. 下一步建议

### Phase 5 后第一优先级

项目功能已完整覆盖 hackathon demo 要求，无紧急任务。

可选（按优先级）：
1. 进行一次真实 demo 彩排：用 Streamlit 走完五页流程并截图归档
2. 如果评委需要，补充 OPENAI_API_KEY 并运行语义验收集成测试（2 skipped 变为 passed）
3. Streamlit UI 样式打磨（颜色、布局，低优先级）
4. 在 README 中添加截图

### 不要做（避免扩大范围）

- 不要接入真实 CAW 写操作
- 不要创建新 Pact
- 不要发起真实 transfer
- 不要实现自动付款逻辑
- 不要把 AI 描述成最终仲裁者
- 不要移除任何 disclaimer

---

## 下一轮接手第一件事

确认 `pip install -e .` 已执行，然后按顺序验证：

```bash
# 1. 全量测试
.venv/bin/python -m pytest tests/ -v
# 期望：437 passed, 2 skipped

# 2. CLI demo
.venv/bin/python scripts/demo.py
# 期望：exit 0，DEMO COMPLETE，无 caw_ token，Explorer URL = [local simulation]

# 3. Streamlit UI
.venv/bin/streamlit run app.py
# 期望：五页 UI 可访问，http://localhost:8501

# 4. Git 工作区
git status
# 期望：干净
```

如果 `import pactbounty` 失败，执行 `pip install -e ".[dev]"` 后重试。
