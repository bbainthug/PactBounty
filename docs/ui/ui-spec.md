# PactBounty — UI Handoff Package（面向 Streamlit）

> 交付对象：前端实现 AI（Streamlit）。本文是 UI 实现规格，不含业务逻辑实现。
> 核心目标：让评委在 3–5 分钟内看懂 **Agent 如何验收、Pact Policy 如何约束、CAW 如何结算**。
> 约束：纯 Streamlit；无复杂动画；不做移动端；不做交易所风格。配套可视参考见 `pactbounty-ui-prototype.html`。

---

## 1. 用户流程（17 步，固定脚本）

```
1  Create Task                  ── 展示任务摘要 + 验收标准 + 报酬 + 收款地址 + 参考资料
2  Load Phase 0 Pact Evidence   ── 载入 Phase 0 已审批 Pact 证据（不创建新 Pact）
3  Submit v1                    ── 展示 v1 交付物（演示用失败样本）
4  Deterministic Verify         ── 确定性规则检查
5  Semantic Verify              ── LLM 分项语义验收
6  v1 Fails                     ── 综合判定不通过
7  Generate Feedback            ── AI 生成修改建议（advisory，非最终仲裁）
8  Submit v2                    ── 展示 v2 交付物（演示用通过样本）
9  Compare v1/v2                ── 版本差异分析
10 Re-verify v2                 ── v2 复验通过
11 v2 Passes                    ── 等待人工确认
12 Run Policy Checks            ── 本地业务策略 + Pact 证据预检 + CAW 执行侧证据
13 Human Confirms               ── 人工第二层确认：确认本次本地模拟结算（Settlement Approval）
14 Local Simulated Settlement   ── 创建本地模拟 receipt（非真实链上交易）
15 Show Phase 0 CAW Evidence    ── 展示 Phase 0 真实证据链：request_id → cobo_tx_id → tx_hash
16 Show Phase 0 Tx Hash + Explorer（真实 Sepolia 链上记录，非 demo 新发起）
17 Receipt + Audit Log          ── 本地 receipt 与完整审计日志
```

映射到 5 个页面：P1=步骤1-2，P2=步骤3/8，P3=步骤4-11，P4=步骤12-13，P5=步骤14-17。

## 2. 五个页面的目标

| 页面 | 目标（一句话） | 评委看到的关键信息 |
|------|--------------|------------------|
| **P1 创建任务 / Pact 证据** | 证明"CAW Pact 给 Agent 的是有限授权，且本 demo 只读取历史证据" | Pact 证据卡片：chain/asset/recipient/max_amount/tx_count=1；来源 Phase 0 REPLAY |
| **P2 提交交付物** | 展示交付物与版本迭代 | v1 FAIL（154字）、v2 PASS（865字）、版本历史 |
| **P3 验收报告** | 展示双层验收（技术亮点），AI advisory | 确定性 ✓/✗ + 语义分项 + 理由/证据摘要 + diff |
| **P4 Policy 与审批** | 展示资金安全闸门 + 两层批准视觉区分 | 三段 Policy + 人工确认门控（本地模拟）+ denial 不自动重试 |
| **P5 Receipt 与审计** | 双轨展示：本地模拟 receipt + Phase 0 真实 CAW 证据链 | 本地 receipt 明确标注；Phase 0 request_id→cobo_tx_id→tx_hash 独立展示 |

## 3. 每页组件清单

**全局（所有页面共享）**
- 顶部状态时间轴 `status_timeline`（贯穿全程，高亮当前 TaskStatus）
- 左侧导航 `sidebar_nav`（5 个步骤项 + 品牌名 + "原型仅供参考"备注）

**P1 创建任务 / Pact 证据**
- 任务摘要卡：`title`、`description`、`amount`（0.001 SETH）、`chain`（SETH/Sepolia）、`payee_address`、`reference_doc`
- `pact_evidence_card`（右侧，含 pact_id、approval_id、status=active、chain、asset、max_amount=0.001 SETH、tx_count=1、来源=Phase 0 REPLAY；**无 Authorize Pact 按钮**）
- `load_pact_evidence_button`（载入 Phase 0 Pact 证据，只读取不写入）
- `authorization_mode_card`（说明 demo 使用 STUB/REPLAY 模式，不调用 CAW 写操作）
- 说明文字：本页不创建新 Pact，不调用 CAW 写操作

**P2 Submit Delivery**
- `markdown_editor`（提交报告）
- `load_sample_buttons`（载入必过 / 必不过样本）
- `submission_meta_card`（版本/时间/状态）
- `version_history_table`
- `submit_button`

**P3 Verification Report**
- `diff_banner`（v1/v2 SubmissionDiff 摘要）
- `deterministic_checklist`（5 项 ✓/✗）
- `semantic_criteria_list`（每条：名称 + 通过徽章 + 证据引用块 + 理由 + 置信度标签）
- `feedback_button`、`continue_button`

**P4 Policy & Approval**
- `two_approval_indicator`（① Pact Approval done → ② Settlement Approval now）
- `local_business_policy_card`（3 项 ✓/✗）
- `pact_preflight_card`（5 项 ✓/✗）
- `caw_enforcement_card`（policy_enforcement_status / policy_denial_reason）
- `approval_buttons`：Approve and Pay / Request Revision / Reject / Cancel
- `denial_banner`（默认隐藏，denied 时显示）

**P5 Receipt 与审计**
- `local_sim_receipt_card`（上方，明确标注 local simulation：tx_hash=`0xdemo-local-simulated-tx`、explorer=`[local simulation — not a real on-chain tx]`、amount=0.001 SETH、status=confirmed）
- `phase0_caw_evidence_section`（下方，蓝色 info 区，独立展示 Phase 0 真实证据）
  - `async_tx_stepper`（4 级：request_id → cobo_transaction_id → transaction_hash → confirmed，数据来自 `phase0/results/`）
  - `phase0_receipt_card`（真实 tx hash、真实 Etherscan URL、block 11007701）
- 区分说明：上方 receipt 是本地模拟；下方 Phase 0 证据是真实 Sepolia 链上记录
- `audit_log_table`（来自 store.load_audit_events，含时间戳）

## 4. 每页布局线框

约定：Streamlit 顶部 `st.markdown` 渲染时间轴 → 主体用 `st.columns`。

**P1**（两列 6:6）
```
[================ 状态时间轴 ================]
 创建任务 / Pact 证据
 展示任务摘要与 Phase 0 CAW Pact 有限授权证据
┌── 左列(任务摘要) ──────┐ ┌── 右列 ──────────────────┐
│ 标题                   │ │ 🔐 CAW Pact 授权证据卡片   │
│ 描述                   │ │  pact_id / status=active  │
│ 报酬：0.001 SETH       │ │  chain=SETH / asset=SETH  │
│ 链：SETH / Sepolia     │ │  max_amount=0.001 SETH    │
│ 收款地址               │ │  tx_count=1               │
│ 参考资料               │ │  来源：Phase 0 REPLAY     │
│ [验收标准列表]         │ │ [载入 Phase 0 Pact 证据]  │
│                        │ │  AuthorizationMode 说明   │
└────────────────────────┘ └──────────────────────────┘
说明：本页不创建新 Pact，不调用 CAW 写操作
```

**P2**（两列 6:6）
```
[时间轴]  Submit Delivery
┌── 左:Markdown 编辑器 ──┐ ┌── 右 ──────────┐
│ [载入必过][载入必不过] │ │ 提交信息卡片    │
│ <textarea 大>          │ │ 版本历史表      │
│                        │ │ [提交并送验收→] │
└────────────────────────┘ └─────────────────┘
```

**P3**（顶部横幅 + 两列 6:6 + 底部按钮）
```
[时间轴]  Verification Report
[🔁 v1→v2 差异摘要横幅]
┌── 左:确定性检查 ──┐ ┌── 右:语义分项 ──────┐
│ ✓ 字数            │ │ [标准1] 通过 + 证据  │
│ ✓ 章节            │ │ [标准2] 通过 + 证据  │
│ ✓ 协议覆盖        │ │ [标准3] 待改 + 证据  │
│ ✓ 引用            │ │                      │
│ ✓ 无占位符        │ │                      │
└───────────────────┘ └──────────────────────┘
[查看 v1 反馈]   [复验通过 →]
```

**P4**（两层批准条 + 两列 + 整宽执行卡 + 按钮）
```
[时间轴]  Policy & Approval
[① Pact Approval done → ② Settlement Approval now]
┌─ 本地业务策略 ─┐ ┌─ Pact 预检 ──┐
│ ✓ 验收通过     │ │ ✓ 链/资产/   │
│ ✓ 未付款       │ │   金额/地址/ │
│ ✓ 需人工确认   │ │   次数       │
└────────────────┘ └──────────────┘
┌─ CAW 执行侧结果（整宽）──────────┐
│ enforcement_status / denial_reason│
│ denial 铁律说明                   │
│ [Approve&Pay][Revision][Reject][Cancel]│
└───────────────────────────────────┘
[denial 横幅(条件显示)]
```

**P5**（两区块 + 整宽 audit log）
```
[时间轴]  Receipt 与审计

┌─ 本地模拟 Receipt（整宽）──────────────────────┐
│ ⚠️ Local simulation — not a real on-chain tx  │
│ tx_hash: 0xdemo-local-simulated-tx            │
│ explorer: [local simulation]                  │
│ amount: 0.001 SETH  status: confirmed         │
└────────────────────────────────────────────────┘

┌─ Phase 0 真实 CAW 证据（蓝色区，整宽）──────────┐
│ ✓ request_id → ✓ cobo_tx_id →                 │
│ ✓ transaction_hash → ✓ confirmed              │
│ 真实 tx hash: 0xb684d1...                      │
│ 真实 explorer: sepolia.etherscan.io/tx/...    │
│ block: 11007701（Phase 0 历史记录，非本次发起）  │
└────────────────────────────────────────────────┘

┌── Audit Log（整宽）────────────────────────────┐
│ 时间 | event_type | detail                     │
│ ...                                            │
└────────────────────────────────────────────────┘
```

## 5. 每页所有状态

用 `st.session_state.task_status` 驱动；各页根据它渲染不同变体。

**P1**：`empty`（未填）/ `filling`（填写中）/ `pact_pending`（pending_approval 徽章黄）/ `pact_active`（active 徽章绿，授权完成）。

**P2**：`v1_editing` / `v1_submitted` / `v2_editing` / `v2_submitted`。版本历史按已提交版本动态增行。

**P3**：`verifying`（加载态）/ `v1_failed`（含红色不通过项 + 显示反馈按钮）/ `v2_passed`（全绿 + diff 横幅 + 复验通过按钮）。

**P4**：`awaiting_approval`（默认，按钮可点）/ `policy_denied`（denial 横幅显示，禁止重试）/ `approved`（按钮禁用，跳 P5）。

**P5**：`settling`（stepper 走到 transaction_hash=轮询中，receipt 状态 SETTLING）/ `settled`（全点亮，tx hash + explorer 链接 + 状态 SETTLED 绿）/ `failed`（最后一级红，提示人工介入）。

## 6. 主按钮与次按钮

| 页面 | 主按钮（primary，强调色） | 次按钮（secondary/ghost） |
|------|--------------------------|--------------------------|
| P1 | 载入 Phase 0 Pact 证据 | — |
| P2 | 提交并送验收 → | 载入演示用 v1 失败样本 / 载入演示用 v2 通过样本 |
| P3 | 复验通过 → | 查看 v1 反馈 |
| P4 | ✅ 确认付款（本地模拟）（绿） | Request Revision（黄）/ Reject（红框）/ Cancel（红框） |
| P5 | — | —（数据自动加载，explorer 链接为文本链接） |

> Streamlit 实现：主按钮 `st.button(..., type="primary")`；次按钮 `type="secondary"`。每页同时只有 1 个主按钮。

## 7. 复用组件清单

实现为可复用函数（Streamlit 无原生组件库，用函数封装 + `st.markdown` unsafe_allow_html）。

| 组件 | 函数签名（建议） | 用途 |
|------|-----------------|------|
| 状态时间轴 | `render_timeline(current_status)` | 全页顶部，高亮当前阶段 |
| 检查项 | `render_check_item(name, passed, detail)` | P3 确定性 / P4 policy 行（✓绿 / ✗红） |
| 语义分项卡 | `render_criterion(name, verdict, quote, reason, confidence)` | P3 每条语义标准 |
| 状态徽章 | `badge(text, color)` | green/yellow/red/gray 小标签 |
| 信息卡 | `info_card(title, kv_dict)` | 通用 key-value 卡片（meta/receipt） |
| Pact 许可证卡 | `render_pact_card(fields, status)` | P1 授权许可证 |
| 横幅 | `banner(text, kind)` | green/red，用于 diff 摘要 / denial |
| 异步步骤器 | `render_stepper(steps)` | P5 四级交易状态 |
| 置信度标签 | `confidence_tag(level)` | low/medium/high（不显示百分比） |

## 8. 统一设计规则

- **配色**（浅色专业演示控制台）：页面背景 `#f6f8fb`，卡片背景 `#ffffff`，边框 `#e2e8f0`，正文 `#1e293b`，次要文字 `#64748b`，主色 `#2563eb`。语义色：绿 `#16a34a`、黄 `#d97706`、红 `#dc2626`、灰 `#94a3b8`、本地模拟标签紫 `#7c3aed`、Phase 0 证据蓝 `#0369a1`。
- **颜色语义统一全程**：绿=通过/完成，黄=等待人工/当前步骤，红=失败/拒绝，灰=未到达，蓝=真实 CAW/Phase 0 证据，紫=本地模拟。任何页面不得违反此约定。
- **字体**：系统无衬线为主；地址/哈希/ID 等用等宽字体（`ui-monospace`）。
- **金额**：一律字符串展示，禁用 float 渲染；带资产单位（如 `0.001 SETH`）。不得出现 `testUSDC`。
- **间距**：卡片圆角 12px，内边距 16–20px，卡片间距 18px。
- **页面宽度**：`st.set_page_config(layout="wide")`；主体最大宽度约 1000px。
- **标题层级**：页标题 22px 粗体 + 一行灰色副标题说明该页目标。
- **Streamlit 主题**：在 `.streamlit/config.toml` 设 `base="light"`、`primaryColor="#2563eb"` 等，不使用深色主题。

## 9. 错误、加载、空状态

| 场景 | 表现 |
|------|------|
| **空状态** P1 未填 | 表单留 placeholder；Pact 卡片字段显示 `—`，徽章 `pending_approval` 灰/黄 |
| **空状态** P2 未提交 | 编辑器空 + placeholder；版本历史表显示"暂无提交" |
| **加载** P3 验收中 | `st.spinner("Agent 验收中…")` + 时间轴停在 VERIFYING（黄） |
| **加载** P5 轮询中 | transaction_hash 一级显示"轮询中…" + `st.spinner`；receipt 状态 SETTLING |
| **错误** P4 policy denied | 红色 `denial_banner`：显示 `policy_denial_reason` + "已暂停，转人工处理"；**不出现自动重试按钮** |
| **错误** P5 交易失败 | stepper 最后一级红；提示"交易失败，需人工介入/重试（先按 request_id 查询）" |
| **错误** 通用 | 用 `st.error()` 显示简短原因；不弹技术栈堆栈 |
| **LLM 超时** P3 | `st.warning("语义验收超时，可重试")`，确定性检查结果照常显示 |

## 10. 每页验收标准（实现完成的判定）

**P1**：任务摘要 6 字段展示正确（0.001 SETH / SETH / Sepolia）；Pact 证据卡片显示 Phase 0 数据（pact_id、status=active、max_amount=0.001 SETH、tx_count=1）；无 Authorize Pact 按钮；时间轴高亮 PACT_EVIDENCE_LOADED。
**P2**：可输入/载入样本；显示当前版本与时间；版本历史随提交增行；提交后时间轴到 SUBMITTED。
**P3**：确定性 5 项各有 ✓/✗ 与 detail；语义每条含通过徽章+证据引用块+理由+置信度档位；v2 时显示 diff 横幅；不通过时可见反馈入口。
**P4**：三段 Policy 各自分块且每项有 ✓/✗+理由；两层批准指示器正确；四个按钮可点；触发 denial 时显示横幅且无重试按钮。
**P5**：上方本地模拟 receipt 有醒目的 local simulation 标注，tx_hash=`0xdemo-...`，无 etherscan.io 链接；下方 Phase 0 证据区（蓝色）独立展示真实 request_id→cobo_tx_id→tx_hash 证据链、真实 Etherscan URL（block 11007701）；两区之间有明确区分说明；audit log 每步带时间戳。
**全局**：时间轴在每页正确高亮当前 TaskStatus；颜色语义全程一致。

## 11. 明确不做（视觉与功能）

视觉上不做：
- 不做复杂动画 / 过渡 / 粒子 / 滚动视差（最多 `st.spinner` 与状态点亮）。
- 不做移动端 / 响应式断点（桌面演示即可）。
- 不做交易所风格（K线、深度图、行情红绿闪烁、实时数字跳动）。
- 不做暗黑炫酷"黑客终端"特效、不做品牌插画/3D。
- 不做多主题切换、不做国际化多语言。

功能上不做（属后端或超范围）：
- 不做真实链上下单 UI、不做钱包连接弹窗（WalletConnect 等）。
- 不做多任务列表 / 任务市场 / 搜索筛选。
- 不做用户登录注册 / 权限管理界面。
- 不做三次以上重交的 UI（只 v1→v2）。
- 不做自动重试付款按钮（与 denial 铁律冲突）。
- 不在前端拼接/虚构 CAW SDK 调用；UI 只展示后端返回的状态字段。

## 12. Demo 操作路径（从头到尾，评委演示用）

```
0. 打开应用（wide 布局，浅色主题，停在 P1，时间轴全灰）
1. P1：展示 Restaking 任务摘要（0.001 SETH / Sepolia）
       → 指向右侧 Pact 证据卡片
       讲："这是 Phase 0 已验证的有限授权——只能这条链、这个地址、0.001 SETH、只能一次"
       → 点 [载入 Phase 0 Pact 证据]，Pact 状态显示 active，时间轴亮 PACT_EVIDENCE_LOADED
       → 说明："本 demo 不创建新 Pact，这是历史验证证据"
2. P2：点 [载入演示用 v1 失败样本] → [提交并送验收]，时间轴到 SUBMITTED
3. P3：展示确定性检查（部分✗）+ 语义分项 + 理由/证据摘要 → v1 不通过
       讲："规则挡格式，LLM 判语义，每条给检查理由"
       → 点 [查看 v1 反馈]（展示 6 条 AI 修改建议，提示 AI 只是 advisory）
4. P2：点 [载入演示用 v2 通过样本] → 提交 v2
5. P3：顶部出现 v1/v2 diff 横幅（+711字，fixed issues），全部通过 → 点 [复验通过 →]
6. P4：依次指三段 Policy（本地业务 / Pact 预检 / CAW 执行侧证据）
       指两层批准条："Pact 授权是第一层（Phase 0 已完成），确认付这笔是第二层"
       → 点 [✅ 确认付款（本地模拟）]，时间轴到 AWAITING / SETTLED（本地）
7. P5：上方本地模拟 receipt 标注 local simulation
       下方 Phase 0 真实 CAW 证据区（蓝色）：stepper 展示 request_id ✓、cobo_tx_id ✓、tx_hash ✓、confirmed ✓
       讲："CAW 是异步的，先有请求号和交易号，链上广播后才有 tx hash；这是 Phase 0 的真实链上记录"
       → 指真实 Etherscan 链接（block 11007701）
8. 指 audit log："全流程留痕，每一步可复盘"
   收尾："AI 验收、Pact 约束边界、人保留最终确认、Phase 0 已验证 CAW 可执行结算。demo 不真实转账。"
```

> 总时长目标 3–5 分钟。建议录屏前用固定样本预跑 2–3 遍。Phase 0 真实 tx hash 在 P5 下方证据区展示，无需依赖网络请求。
