# PactBounty — 中文演示讲稿

> 适用于录屏或现场演示，预计时长 3–5 分钟。
> 保留关键英文术语：CAW、Policy、Receipt、Replay、STUB、local simulation。

---

## 开场（30 秒）

"当前的链上悬赏平台存在一个信任缺口：研究者提交报告后，谁来判断质量是否达标、是否值得付款？人工评审在规模化时很慢、且标准不一致。PactBounty 的核心问题是：AI 能否自动完成验收判断、生成结构化修改反馈、并准备一份可审计的付款建议——同时保留人工确认作为最终关卡？"

---

## 问题与方案（45 秒）

**痛点：**
- 研究类悬赏需要主观质量判断才能付款
- 纯人工评审慢；无评审直接自动打款风险高
- 从提交到验收到付款授权，没有可追溯的审计链

**PactBounty 的解法：**
1. AI 运行 6 条确定性规则（字数、必要章节、协议覆盖率、参考来源、无占位符、无重复填充）
2. AI 运行 6 个语义维度（机制说明、协议比较、风险具体性、事实准确性等）
3. 若提交不通过，AI 生成结构化修改反馈
4. AI 追踪 v1 → v2 的版本改进（Jaccard 相似度差异分析）
5. AI 生成含 8 项 Policy 检查的付款建议
6. **人工显式确认**后，才创建结算意图
7. 每个步骤都记录为不可篡改的审计事件

---

## 演示操作步骤（2 分钟）

### 第 1 页 — 创建任务

"这是本次演示的悬赏任务：一份 Restaking 生态研究报告，金额 0.001 SETH，Sepolia 测试网。验收标准是固定的：800 字以上、必要章节、协议覆盖、无占位符。"

点击 **▶ 运行完整演示流程**。

### 第 2 页 — 提交交付物

"v1 被拒绝——只有 154 字，缺少协议比较，EigenLayer 的机制描述有事实错误。AI 给出了 6 条具体反馈：补充字数、修正机制说明、添加协议比较等。

v2 通过了——865 字，6 条确定性规则全部通过，6 个语义维度全部通过。差异分析显示增加了 711 字，mechanism_explanation 和 factual_conflicts 等问题已修复。"

### 第 3 页 — 验收报告

"这里是完整的验收报告，确定性和语义结果都可以看到。每份报告都包含免责声明：AI 是建议性的，不是最终仲裁者（AI is advisory, not the final arbiter）。"

### 第 4 页 — Policy 与审批

"生成付款建议之前，系统运行 8 项 Policy 检查：验收已通过、未重复结算、金额一致、收款方一致、链/代币一致、CAW boundary 可用、无拒绝风险。全部通过——Policy: ALLOWED。

注意：系统需要人工确认才能继续，不会自动放款。"

点击 **✅ 确认付款（仅限本地模拟）**。

### 第 5 页 — Receipt 与审计

"确认后执行结算。Receipt 显示的是本地模拟（local simulation）——tx hash 以 `0xdemo-` 开头，明确标注为非真实链上交易。

下方展示的是 Phase 0 的真实证据：一笔在 Sepolia 测试网上的真实交易，tx hash `0xb684d1...`，block 11007701，可在 Etherscan 上核查。

审计日志显示了覆盖完整生命周期的 15+ 条事件。"

---

## CAW 集成亮点（30 秒）

"Cobo Agentic Wallet 的集成在 Phase 0 完成了真实验证：
- 在 CAW 平台创建了真实 Pact，通过手机 App 完成审批
- 通过 CAW Policy 引擎执行了真实的 SETH 转账
- 验证了超额转账被 Policy 拒绝（TRANSFER_LIMIT_EXCEEDED）
- 链上追踪确认交易到 block 11007701

这些真实 CAW 证据以只读 REPLAY 模式嵌入在 demo 中。演示本身不发起新的 CAW API 调用——所有结算均为 local simulation，明确标注。"

---

## LLM 接入说明（15 秒，可选）

"语义验收引擎支持三种模式：

- **Mock 模式（默认）**：离线运行，无需 API key，适合评审复现
- **DeepSeek Live LLM（推荐）**：设置 `DEEPSEEK_API_KEY` 后自动启用 deepseek-chat，已通过验证（score=0.95）
- **OpenAI Live LLM（备选）**：设置 `OPENAI_API_KEY` 后启用 gpt-4o-mini

可运行：`.venv/bin/python scripts/llm_smoke.py` 验证真实 LLM 接入。证据保存在 `phase0/results/llm_smoke_evidence.json`。

无论哪种模式，AI 验收结果始终是 advisory，不是最终仲裁者——系统不会因为 AI 判断而自动放款。"

---

## 安全边界总结（30 秒）

| 声明 | 证据 |
|------|------|
| AI 是建议性的，非最终仲裁者 | 每份报告和付款建议都有免责声明 |
| 必须人工确认 | `human_confirmed=True` 门控，缺失则不创建结算意图 |
| 不自动放款 | 无显式确认则结算流程被阻断 |
| 真实 CAW 已验证 | Phase 0 在 Sepolia 的真实 tx，block 11007701 |
| Demo 是本地模拟 | Receipt 标注为 `[local simulation — not a real on-chain tx]` |
| 完整审计链 | 每个任务 15+ 条不可变 JSONL 审计事件 |

---

## 结语（15 秒）

"PactBounty 展示了 AI Agent 可以在规模化场景下处理结构化的质量验收和 Policy 门控的付款准备——同时保留人工最终授权。Cobo Agentic Wallet 提供了让这套机制在链上可信运行的 Policy 执行层。"
