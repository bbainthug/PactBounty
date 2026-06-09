# PactBounty — Judge-Facing UI Spec for Streamlit

> 交付对象：Streamlit UI 实现者。本文只定义展示层规格，不改业务逻辑。
> 核心目标：让评委在 3-5 分钟内看懂 **AI 如何验收、CAW 如何限权、人工如何始终控制付款**。

---

## 1. 设计目标

PactBounty 的 UI 不是普通后台表单，而是一个评审演示控制台。第一屏必须在 5 秒内讲清楚：

> AI 验收交付物，人工确认放款，CAW 提供链上 Policy 证据。

本次重构只优化展示方式，不新增真实资金能力。UI 必须清楚区分：

| 类型 | 含义 | UI 展示原则 |
|------|------|-------------|
| Phase 0 real CAW evidence | 已完成的真实 Sepolia 测试网 Pact、transfer、denial、tx hash | 可以展示真实 explorer 链接，但必须标注为历史验证证据 |
| Demo local simulation | 当前 Streamlit 演示中的本地结算流程 | 不能展示真实 explorer 链接，必须标注 local simulation |
| Human approval | 人工确认当前这笔付款建议 | 必须在结算前单独展示，不能被 AI 自动跳过 |
| AI acceptance | 验收与反馈建议 | advisory，不能说成最终仲裁 |

---

## 2. 不可违反的边界

1. UI 不调用真实 CAW 写操作。
2. UI 不创建新 Pact。
3. UI 不发起真实 transfer。
4. UI 不打印或保存任何 API key 明文。
5. UI 不把 local simulated receipt 描述成真实链上交易。
6. UI 不把 Phase 0 历史交易描述成当前 demo 新发起的交易。
7. UI 不把 AI 描述成最终仲裁者。
8. UI 不暗示 PactBounty 是 escrow 或自动放款系统。

---

## 3. 固定演示流程

当前 demo 使用固定样本和 Phase 0 证据回放，演示流程如下：

```text
1  Create Task                         展示 Restaking 研究任务
2  Load Phase 0 Pact Evidence           载入已审批 Pact 证据，不创建新 Pact
3  Submit v1                            展示 v1 交付物
4  Deterministic Verify                 运行确定性规则检查
5  Semantic Verify                      运行语义验收
6  v1 Fails                             v1 综合判定不通过
7  Generate Feedback                    AI 生成修改建议
8  Submit v2                            展示修复后的 v2
9  Compare v1/v2                        展示版本差异
10 Re-verify v2                         v2 复验通过
11 Await Human Approval                 停在人工确认门禁
12 Run Policy Checks                    展示本地业务 Policy + CAW Pact evidence
13 Human Confirms Settlement            人工确认本地模拟结算
14 Local Simulated Settlement           创建本地模拟 receipt
15 Show Phase 0 CAW Async Evidence      展示真实 request_id -> cobo_tx_id -> tx_hash
16 Receipt + Audit Log                  展示本地 receipt 与审计日志
17 Safety Boundary Recap                总结 demo 不转账、Phase 0 已验证真实 CAW
```

映射到 5 页：

| 页面 | 覆盖步骤 | 核心叙事 |
|------|----------|----------|
| Page 1 — 创建任务 / Pact 证据 | 1-2 | CAW 给 Agent 的是有限授权，而且本 demo 只读取 Phase 0 证据 |
| Page 2 — 提交交付物 | 3, 8 | v1 失败、v2 修复，展示版本迭代 |
| Page 3 — 验收报告 | 4-11 | AI 验收有规则、有理由、有反馈，但不是最终仲裁 |
| Page 4 — Policy 与人工审批 | 12-13 | 付款前必须过 Policy，并由人确认 |
| Page 5 — Receipt 与审计 | 14-17 | 当前 receipt 是本地模拟；真实 CAW 证据来自 Phase 0 |

---

## 4. 全局 UI 结构

### 4.1 始终可见的流程时间轴

每页顶部或 sidebar 顶部都要显示同一条流程时间轴：

```text
创建任务 -> Pact 证据 -> v1 失败 -> AI 反馈 -> v2 通过 -> Policy 通过 -> 等待人工 -> 本地 Receipt -> 真实 CAW 证据
```

颜色语义全程统一：

| 颜色 | 含义 |
|------|------|
| 绿色 | 已通过 / 已完成 |
| 黄色 | 等待人工 / 当前步骤 |
| 红色 | 失败 / 拒绝 / denial |
| 灰色 | 未到达 |
| 蓝色 | CAW / Phase 0 真实证据 |

时间轴不能暗示当前 demo 正在真实上链。涉及真实链上证据的节点必须写清楚 `Phase 0 evidence`。

### 4.2 视觉风格

采用浅色、专业、评审友好的演示控制台风格，不使用默认 Streamlit 黑灰表单感。

| 元素 | 建议 |
|------|------|
| 页面背景 | 浅灰白，例如 `#f6f8fb` |
| 卡片背景 | 白色 |
| 主色 | CAW / 证据蓝，例如 `#2563eb` |
| 成功色 | 绿色 `#16a34a` |
| 等待色 | 黄色 `#d97706` |
| 错误色 | 红色 `#dc2626` |
| 本地模拟标签 | 紫色或灰紫，避免与真实链上蓝色混淆 |
| 真实链上标签 | 蓝色，明确标注 Sepolia / Phase 0 |

避免大量 disabled input。固定信息优先用摘要卡、证据卡、步骤卡、指标块展示。

### 4.3 顶部主张

每页顶部保留一句主张或短副标题：

```text
AI 验收交付物，人工确认放款，CAW 提供链上 Policy 证据。
```

---

## 5. Page 1 — 创建任务 / Pact 授权证据

### 目标

从表单页改成“任务摘要 + CAW 有限授权证据”的演示页。评委应看到：Agent 不是随便管钱，CAW Pact 明确限制了链、资产、地址、金额和次数。

### 布局

两列布局：

```text
左侧：任务摘要 + 验收标准 + 参考资料
右侧：CAW Pact 授权证据卡片 + 安全边界说明
```

### 必须展示

任务摘要：

| 字段 | 当前值 |
|------|--------|
| 任务 | Restaking 生态研究报告 |
| 报酬 | 0.001 SETH |
| 链 | SETH / Sepolia |
| 收款地址 | `0x95484b476b20909a4cd7f1dd0e6d18fc888d1cd5` |
| 参考资料 | `reference_docs/restaking_brief.md` |

Pact 证据卡片：

| 字段 | 当前值 |
|------|--------|
| pact_id | `94981efb-5ab7-47e3-970b-a9177da3f534` |
| approval_id | `76818b2b-497c-4afb-86b4-f6836c4a7dc0` |
| status | active |
| chain | SETH |
| asset | SETH |
| max_amount | 0.001 SETH |
| tx_count | 1 |
| source | Phase 0 REPLAY evidence |

### 按钮文案

不要使用 `Authorize Pact`，因为 demo 不创建新 Pact。

推荐按钮：

```text
载入 Phase 0 Pact 授权证据
查看已授权 Pact 证据
```

按钮点击后只读取已提交证据并点亮时间轴的 `Pact 证据` 节点。

### 必须说明

```text
本页面不创建新 Pact，不调用 CAW 写操作，只展示 Phase 0 已验证的 Pact 授权证据。
```

---

## 6. Page 2 — 提交交付物

### 目标

让评委直观看到 v1 为什么失败、v2 如何修复。

### 布局

使用 v1 / v2 对比结构，而不是单个大文本框。

```text
顶部：版本状态摘要
中部：v1 与 v2 对比卡片
底部：版本历史与样本加载控制
```

### 展示要求

| 模块 | 内容 |
|------|------|
| v1 卡片 | FAIL、154 words、失败摘要、提交时间 |
| v2 卡片 | PASS、865 words、修复摘要、提交时间 |
| 样本控制 | 载入必不过样本、载入必过样本 |
| 版本历史 | v1 submitted -> v1 failed -> v2 submitted -> v2 passed |

### 文案边界

样本按钮必须写成 demo 控制，不要暗示真实生产上传：

```text
载入演示用 v1 失败样本
载入演示用 v2 通过样本
```

---

## 7. Page 3 — 验收报告

### 目标

这是技术亮点页。必须证明 AI 验收不是空口评分，同时明确 AI 只是 advisory。

### 顶部摘要

用指标块展示：

| 指标 | 值 |
|------|---|
| v1 | FAIL |
| feedback | 6 items |
| v2 | PASS |
| diff | +711 words |
| final state | awaiting human approval |

### 确定性检查

使用清单或卡片展示：

| 检查项 | 显示 |
|--------|------|
| 字数 | 通过 / 不通过 + 理由 |
| 必要章节 | 通过 / 不通过 + 理由 |
| 协议覆盖 | 通过 / 不通过 + 理由 |
| 引用线索 | 通过 / 不通过 + 理由 |
| 占位符 | 通过 / 不通过 + 理由 |
| 重复填充 | 通过 / 不通过 + 理由 |

### 语义验收

每个语义维度一张卡片：

| 元素 | 说明 |
|------|------|
| 维度名称 | 例如 mechanism explanation、protocol comparison |
| 结果徽章 | PASS / FAIL |
| 理由 | 来自当前验收结果 |
| 证据摘要 | 可以展示失败原因、参考资料依据、报告段落摘要 |
| 置信度 | 只有当前数据有明确来源时才显示 low / medium / high |

如果当前数据没有真实原文 quote，不要编造引用块。可以使用：

```text
证据摘要：v1 缺少协议比较；v2 补充 EigenLayer、Symbiotic、Karak 的机制差异与风险描述。
```

### v1/v2 diff

用绿色表示新增和已修复问题，用红色表示 v1 原问题。不要为了好看编造逐字 diff。

### 必须说明

```text
AI 验收结果用于辅助判断，不是最终仲裁。付款仍需人工确认。
```

---

## 8. Page 4 — Policy 与人工审批

### 目标

把资金安全讲清楚：验收通过不等于自动付款，付款前还要过 Policy，并由人确认。

### 三段 Policy 面板

1. Local Business Policy
   - 验收已通过
   - 未重复结算
   - 金额一致
   - 收款地址一致
   - chain/token 一致
   - 等待人工确认

2. CAW Pact Preflight
   - Pact evidence 已载入
   - Pact status active
   - chain SETH
   - token SETH
   - max_amount 0.001 SETH
   - tx_count 1

3. CAW Enforcement Evidence
   - Phase 0 positive transfer confirmed
   - Phase 0 denial evidence: `TRANSFER_LIMIT_EXCEEDED`
   - 当前 demo 不重新执行 CAW transfer

### 两层批准必须分开

用独立提示条展示：

```text
第一层：Pact Approval
含义：Phase 0 中人工通过手机 App 授权 Agent 的有限能力。
状态：active via Phase 0 evidence。

第二层：Settlement Approval
含义：当前任务是否由人确认支付。
状态：等待人工确认 / 已人工确认。
```

### 按钮

主按钮：

```text
Approve and Pay（本地模拟）
```

次按钮：

```text
Request Revision
Reject
Cancel
```

所有按钮都只能改变本地 demo 状态，不能发起真实 CAW 写操作。

### Denial 展示

Phase 0 denial 必须用红色证据卡展示：

```text
Policy denial: TRANSFER_LIMIT_EXCEEDED
处理方式：暂停流程，转人工处理。没有自动重试。
```

不要出现自动重试付款按钮。

---

## 9. Page 5 — Receipt 与 Audit Log

### 目标

同时展示两条线，并且让评委不会混淆：

1. 当前 demo 的 local simulated receipt。
2. Phase 0 的真实 CAW 异步链路证据。

### 上半部分：当前 demo local simulated receipt

必须醒目标注：

```text
Local simulation — not a real on-chain transaction.
```

字段：

| 字段 | 值 |
|------|---|
| tx_hash | `0xdemo-local-simulated-tx` 或 `0xdemo-tx-hash-local-only` |
| explorer | `[local simulation — not a real on-chain tx]` |
| amount | 0.001 SETH |
| status | confirmed local only |

不得把 demo tx hash 拼成 Etherscan URL。

### 下半部分：Phase 0 真实 CAW 异步证据

用 stepper 展示：

```text
request_id -> cobo_transaction_id -> transaction_hash -> explorer
```

字段：

| 字段 | 值 |
|------|---|
| request_id | `pactbounty-phase0-positive-001` |
| cobo_transaction_id | `2bfe5431-1145-4e44-bbbf-b6218df31aea` |
| transaction_hash | `0xb684d10629d78b413c7eeeb79f1661dd9ab6504c1567a07e068bbdad08abf9fe` |
| explorer | Sepolia Etherscan real URL |
| block | 11007701 |

真实 explorer 只出现在 Phase 0 证据区域。

### Audit Log

使用时间线或表格展示 15 个事件：

```text
task_created
status_open
status_in_review
submission_v1_saved
acceptance_v1
feedback_generated
status_open
status_in_review
submission_v2_saved
acceptance_v2
status_accepted
diff_computed
awaiting_human_approval
settlement_intent_created
settlement_confirmed
```

---

## 10. 页面状态

使用当前已有 demo 流程状态，不引入真实资金状态机。

| 状态 | 含义 |
|------|------|
| task_loaded | 固定任务已展示 |
| pact_evidence_loaded | Phase 0 Pact 证据已载入 |
| v1_failed | v1 验收失败并生成反馈 |
| v2_passed | v2 验收通过 |
| awaiting_human_approval | 等待人工确认 |
| human_confirmed | 人工确认已记录 |
| local_receipt_confirmed | 本地模拟 receipt 已生成 |
| phase0_evidence_shown | Phase 0 真实链上证据已展示 |

如果使用更细状态，也必须保证不暗示 UI 正在真实创建 Pact 或真实转账。

---

## 11. 按钮与交互规则

| 页面 | 主按钮 | 行为 |
|------|--------|------|
| Page 1 | 载入 Phase 0 Pact 授权证据 | 读取本地证据，点亮 Pact evidence |
| Page 2 | 载入演示样本 / 送验收 | 使用固定样本，进入验收页 |
| Page 3 | 查看反馈 / 进入 Policy 审批 | 展示已有验收结果，不调用外部服务 |
| Page 4 | Approve and Pay（本地模拟） | 设置 human_confirmed，进入本地模拟结算 |
| Page 5 | 查看 Phase 0 真实证据 | 展示已提交 JSON 证据 |

不得出现：

```text
Authorize Pact
Execute CAW Transfer
Retry Payment Automatically
Create New Pact
Send Real Transfer
```

除非明确写成“历史证据”或“不可在 demo 中执行”。

---

## 12. 实现建议

可以在 `app.py` 中用展示层 helper 封装以下 UI 片段，但不要改核心业务模块：

| 组件 | 用途 |
|------|------|
| Timeline | 全局流程展示 |
| StatusBadge | PASS / FAIL / WAITING / LOCAL SIM / REAL CAW |
| EvidenceCard | 展示 Pact、tx、receipt 证据 |
| PolicyPanel | 展示 Local Business / Pact Preflight / Enforcement Evidence |
| AuditTimeline | 展示 15 个审计事件 |
| Stepper | 展示 Phase 0 request_id -> cobo_tx_id -> tx_hash -> explorer |

组件命名可以由实现者自行调整，不要为了遵守本文而破坏现有代码结构。

---

## 13. 验收标准

1. UI 明显不再像默认 Streamlit 表单。
2. 第一屏能快速讲清 PactBounty 的价值。
3. 全局时间轴每页可见，且状态不误导为真实写操作。
4. Page 1 的 Pact 卡片明确来自 Phase 0 REPLAY evidence。
5. Page 1 不出现现场 `Authorize Pact` 或创建新 Pact 的暗示。
6. Page 3 能说明 AI 验收依据和反馈理由，但不编造 quote。
7. Page 4 能清楚区分 Pact Approval 和 Settlement Approval。
8. Page 4 明确说明 denial 后转人工，无自动重试。
9. Page 5 清楚区分 local simulated receipt 和 Phase 0 real Sepolia tx。
10. Demo receipt 不展示真实 Etherscan 链接。
11. 真实 Etherscan 链接只出现在 Phase 0 证据区域。
12. CLI demo 不受影响。
13. 全量测试通过。
14. Streamlit 启动 smoke 通过。
15. 无真实 CAW 写操作、无新 Pact、无真实 transfer、无 API key 明文。

---

## 14. 明确不做

视觉上不做：

- 不做复杂动画、粒子、滚动视差。
- 不做移动端适配，优先桌面录屏。
- 不做交易所风格 UI。
- 不做黑客终端风。
- 不做多主题切换。

功能上不做：

- 不做真实链上下单 UI。
- 不做 WalletConnect。
- 不做用户登录注册。
- 不做任务市场。
- 不做多任务管理。
- 不做三次以上重交。
- 不做自动付款。
- 不做自动重试付款。
- 不在前端拼接或虚构 CAW SDK 调用。

---

## 15. 评委演示路径

```text
0. 打开应用，看到浅色演示控制台和全局时间轴。
1. Page 1：展示 Restaking 任务，指向右侧 Pact 证据卡。
   讲：这是 Phase 0 已经审批过的 CAW Pact，证明 Agent 的授权是有限的。
2. 点击“载入 Phase 0 Pact 授权证据”，时间轴点亮 Pact evidence。
3. Page 2：展示 v1/v2 对比。
   讲：v1 失败，v2 修复后通过。
4. Page 3：展示确定性检查、语义验收、反馈和 diff。
   讲：AI 给出验收和建议，但不是最终仲裁者。
5. Page 4：展示三段 Policy 和两层批准。
   讲：Pact Approval 是授权 Agent 能做什么；Settlement Approval 是人确认现在付这一笔。
6. 点击“Approve and Pay（本地模拟）”。
   讲：这只进入本地模拟结算，不会真实转账。
7. Page 5：先展示 local simulated receipt。
   讲：这不是链上交易。
8. 再展示 Phase 0 request_id -> cobo_transaction_id -> tx_hash -> explorer。
   讲：真实 CAW 能力已经在 Sepolia 验证过。
9. 最后展示 audit log。
   收尾：Agent 验收、CAW 限权、人最终确认，全程可审计。
```

---

## 16. 实施后最小可验证证明

实现 UI 后必须给出：

1. 更新文件路径。
2. 运行命令和退出码。
3. 全量测试结果。
4. CLI demo 结果。
5. Streamlit 启动 smoke 结果。
6. 五页 UI 改动摘要。
7. Phase 0 real CAW evidence 与 demo local simulation 的区分说明。
8. 无真实 CAW 写操作、无新 Pact、无真实 transfer、无 API key 明文。
9. git commit hash。
