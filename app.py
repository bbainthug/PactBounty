"""PactBounty Streamlit Demo UI.

Five pages:
  1. Create Task
  2. Submit Deliverable (v1 → feedback → v2)
  3. Acceptance Report
  4. Policy & Approval
  5. Receipt & Audit

All data is generated in-session using the fixed demo samples.
No real CAW writes. No new Pact. No real transfer. No API key printed.
"""

import json
from datetime import datetime, timezone
from pathlib import Path

import streamlit as st

import os

ROOT = Path(__file__).parent  # project root — pactbounty installed via pip install -e .

from pactbounty.acceptance.deterministic import AcceptanceConfig
from pactbounty.acceptance.semantic import DIMENSIONS, DimensionResult, SemanticResult
from pactbounty.approval import PaymentProposalError, generate_payment_proposal
from pactbounty.caw.boundary import BoundaryMode, load_boundary
from pactbounty.models import BountyStatus, BountyTask
from pactbounty.orchestrator import AWAITING_HUMAN_APPROVAL, TaskOrchestrator
from pactbounty.settlement_flow import run_settlement_flow
from pactbounty.store import TaskStore

SAMPLES = ROOT / "samples" / "reports"
PHASE0_RESULTS = ROOT / "phase0" / "results"

# ── Page config ───────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="PactBounty 演示",
    page_icon="🔐",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Session state bootstrap ───────────────────────────────────────────────────
def _init_state():
    defaults = {
        "flow_ran": False,
        "flow_result": None,
        "proposal": None,
        "settlement_result": None,
        "task_obj": None,
        "accepted_task": None,
        "store_dir": None,
        "store": None,
        "boundary": None,
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v

_init_state()


# ── Helpers ───────────────────────────────────────────────────────────────────
def _sem_fail() -> SemanticResult:
    failed = ["mechanism_explanation", "protocol_comparison",
              "risk_specificity", "factual_conflicts"]
    dims = (
        [DimensionResult(d, False, 0.2, f"Insufficient — {d.replace('_', ' ')}.", [])
         for d in failed]
        + [DimensionResult(d, True, 0.85, f"Adequate coverage of {d.replace('_', ' ')}.")
           for d in DIMENSIONS if d not in failed]
    )
    return SemanticResult("demo-v1", dims, False, "mock-llm", "restaking_brief.md")


def _sem_pass() -> SemanticResult:
    dims = [DimensionResult(d, True, 0.88, f"Good coverage of {d.replace('_', ' ')}.")
            for d in DIMENSIONS]
    return SemanticResult("demo-v2", dims, True, "mock-llm", "restaking_brief.md")


def _run_demo_flow():
    import tempfile
    data_dir = Path(tempfile.mkdtemp(prefix="pactbounty_ui_"))
    store = TaskStore(data_dir=data_dir)
    boundary = load_boundary(mode=BoundaryMode.STUB)
    NOW = datetime.now(timezone.utc)

    task = BountyTask(
        task_id="demo-task-001",
        title="Restaking Ecosystem Research Report",
        description="Comprehensive analysis of EigenLayer, Symbiotic, and Karak restaking protocols.",
        amount="0.001",
        token_id="SETH",
        chain_id="SETH",
        status=BountyStatus.DRAFT,
        created_at=NOW,
        updated_at=NOW,
    )

    orch = TaskOrchestrator(store=store, det_config=AcceptanceConfig(), boundary=boundary)
    v1 = (SAMPLES / "demo_v1_report.md").read_text(encoding="utf-8")
    v2 = (SAMPLES / "demo_v2_report.md").read_text(encoding="utf-8")

    flow = orch.run(task, v1, v2,
                    registered_recipient="0x95484b476b20909a4cd7f1dd0e6d18fc888d1cd5",
                    v1_sem=_sem_fail(), v2_sem=_sem_pass())

    accepted_task = store.load_task(task.task_id)

    st.session_state.flow_ran = True
    st.session_state.flow_result = flow
    st.session_state.task_obj = task
    st.session_state.accepted_task = accepted_task
    st.session_state.store = store
    st.session_state.boundary = boundary
    st.session_state.store_dir = data_dir
    st.session_state.proposal = None
    st.session_state.settlement_result = None


# ── Sidebar ───────────────────────────────────────────────────────────────────
st.sidebar.title("PactBounty")
st.sidebar.caption("AI 辅助悬赏结算演示 — Cobo Agentic Wallet 赛道")

PAGES = [
    "1️⃣  创建任务",
    "2️⃣  提交交付物",
    "3️⃣  验收报告",
    "4️⃣  Policy 与审批",
    "5️⃣  Receipt 与审计",
]
page = st.sidebar.radio("导航", PAGES)

st.sidebar.divider()
st.sidebar.caption(
    "⚠️ 演示模式 — 所有结算均为**本地模拟**。\n"
    "无真实 CAW 写操作 · 不创建新 Pact · 不发起真实转账。"
)

_sem_mode = "Live LLM (gpt-4o-mini)" if os.environ.get("OPENAI_API_KEY", "").strip() else "Mock（离线）"
st.sidebar.caption(f"🤖 语义验收模式：**{_sem_mode}**")

if st.sidebar.button("🔄 重置演示", use_container_width=True):
    for k in list(st.session_state.keys()):
        del st.session_state[k]
    _init_state()
    st.rerun()


# ── Page 1: Create Task ───────────────────────────────────────────────────────
if page == PAGES[0]:
    st.title("创建悬赏任务")
    st.info("本页展示固定演示任务。实际产品中，任务发布方可自行填写任务详情。")

    col1, col2 = st.columns(2)
    with col1:
        st.subheader("任务详情")
        st.text_input("任务标题", value="Restaking 生态研究报告", disabled=True)
        st.text_area("任务描述",
                     value="对 EigenLayer、Symbiotic 和 Karak Restaking 协议的综合分析。",
                     disabled=True, height=80)
        st.text_input("收款地址", value="0x95484b476b20909a4cd7f1dd0e6d18fc888d1cd5", disabled=True)

    with col2:
        st.subheader("付款条款")
        st.text_input("金额", value="0.001", disabled=True)
        st.text_input("代币", value="SETH（Sepolia 测试网）", disabled=True)
        st.text_input("链", value="SETH", disabled=True)

    st.divider()
    st.subheader("验收标准")
    criteria = [
        "原创内容不少于 800 字",
        "必须包含以下章节：引言、协议分析、风险分析、结论",
        "覆盖至少 2 个 Restaking 协议，有实质性比较",
        "至少 3 个参考来源标注（URL、引文等）",
        "不含占位符内容（TODO、TBD、FIXME）",
        "不含重复填充（重复行比例 ≤ 15%）",
    ]
    for c in criteria:
        st.markdown(f"- {c}")

    st.divider()
    if not st.session_state.flow_ran:
        if st.button("▶ 运行完整演示流程", type="primary", use_container_width=True):
            with st.spinner("正在运行演示流程（v1 失败 → 反馈 → v2 通过）..."):
                _run_demo_flow()
            st.success("演示流程完成。请切换到其他页面查看结果。")
    else:
        st.success("✅ 演示流程已运行。请切换到其他页面查看结果。")


# ── Page 2: Submit Deliverable ────────────────────────────────────────────────
elif page == PAGES[1]:
    st.title("提交交付物")

    if not st.session_state.flow_ran:
        st.warning("请先在**创建任务**页面运行演示流程。")
        st.stop()

    flow = st.session_state.flow_result
    tab1, tab2 = st.tabs(["📄 v1（首次提交）", "📄 v2（修订提交）"])

    with tab1:
        st.subheader("v1 — 首次提交")
        v1_text = (SAMPLES / "demo_v1_report.md").read_text(encoding="utf-8")
        st.text_area("内容", v1_text, height=300, disabled=True)
        st.metric("字数", len(v1_text.split()))

        if flow.v1_report:
            r = flow.v1_report
            status = "❌ 未通过" if not r.overall_passed else "✅ 已通过"
            st.subheader(f"验收结果：{status}")

            col1, col2 = st.columns(2)
            with col1:
                st.markdown("**确定性检查**")
                for c in r.deterministic.checks:
                    icon = "✅" if c.passed else "❌"
                    st.markdown(f"{icon} `{c.rule_id}` — {c.reason[:80]}")

            with col2:
                st.markdown("**语义检查**")
                for d in r.semantic.dimensions:
                    icon = "✅" if d.passed else "❌"
                    st.markdown(f"{icon} `{d.dimension}`（评分：{d.score:.2f}）")

            if r.feedback and r.feedback.has_feedback:
                st.subheader("📋 修改反馈")
                for i, item in enumerate(r.feedback.items, 1):
                    with st.expander(f"{i}. [{item.source}] {item.rule_or_dimension}"):
                        st.markdown(f"**问题：** {item.problem}")
                        st.markdown(f"**建议：** {item.suggestion}")

    with tab2:
        st.subheader("v2 — 修订提交")
        v2_text = (SAMPLES / "demo_v2_report.md").read_text(encoding="utf-8")
        st.text_area("内容", v2_text, height=300, disabled=True)
        st.metric("字数", len(v2_text.split()))

        if flow.v2_report:
            r = flow.v2_report
            status = "✅ 已通过" if r.overall_passed else "❌ 未通过"
            st.subheader(f"验收结果：{status}")

            col1, col2 = st.columns(2)
            with col1:
                st.markdown("**确定性检查**")
                for c in r.deterministic.checks:
                    icon = "✅" if c.passed else "❌"
                    st.markdown(f"{icon} `{c.rule_id}` — {c.reason[:80]}")

            with col2:
                st.markdown("**语义检查**")
                for d in r.semantic.dimensions:
                    icon = "✅" if d.passed else "❌"
                    st.markdown(f"{icon} `{d.dimension}`（评分：{d.score:.2f}）")

        if flow.diff_summary:
            st.subheader("📊 v1 → v2 差异分析")
            diff = flow.diff_summary
            col1, col2, col3 = st.columns(3)
            col1.metric("字数变化", f"+{diff['word_count_delta']}")
            col2.metric("已修复问题", len(diff.get("fixed_issues", [])))
            col3.metric("剩余问题", len(diff.get("remaining_issues", [])))

            if diff.get("fixed_issues"):
                st.markdown("**已修复：** " + ", ".join(f"`{x}`" for x in diff["fixed_issues"]))
            if diff.get("added_sections"):
                st.markdown("**新增章节：** " + ", ".join(diff["added_sections"]))


# ── Page 3: Acceptance Report ─────────────────────────────────────────────────
elif page == PAGES[2]:
    st.title("验收报告")

    if not st.session_state.flow_ran:
        st.warning("请先在**创建任务**页面运行演示流程。")
        st.stop()

    flow = st.session_state.flow_result
    st.info(f"最终流程状态：**{flow.final_state}**")

    col1, col2 = st.columns(2)
    with col1:
        st.metric("v1 结果", "未通过 ❌" if not flow.v1_report.overall_passed else "已通过 ✅")
    with col2:
        st.metric("v2 结果", "已通过 ✅" if flow.v2_report.overall_passed else "未通过 ❌")

    st.subheader("v2 完整验收报告")
    if flow.v2_report:
        report_text = flow.v2_report.as_text()
        st.code(report_text, language=None)

    st.subheader("步骤日志")
    for step in flow.steps:
        icon = "✅" if step.status == "ok" else ("❌" if step.status == "fail" else "⊘")
        st.markdown(f"{icon} **{step.step_name}** — {step.detail}")


# ── Page 4: Policy & Approval ─────────────────────────────────────────────────
elif page == PAGES[3]:
    st.title("Policy 与审批")

    if not st.session_state.flow_ran:
        st.warning("请先在**创建任务**页面运行演示流程。")
        st.stop()

    flow = st.session_state.flow_result
    accepted_task = st.session_state.accepted_task
    boundary = st.session_state.boundary

    if flow.final_state != AWAITING_HUMAN_APPROVAL and flow.final_state != "v2_failed":
        st.error(f"意外的流程状态：{flow.final_state}")
        st.stop()

    if st.session_state.proposal is None and flow.v2_report and flow.v2_report.overall_passed:
        try:
            proposal = generate_payment_proposal(
                task=accepted_task,
                acceptance_report=flow.v2_report,
                registered_recipient="0x95484b476b20909a4cd7f1dd0e6d18fc888d1cd5",
                boundary=boundary,
            )
            st.session_state.proposal = proposal
        except PaymentProposalError as e:
            st.error(f"无法生成付款建议：{e}")
            st.stop()

    proposal = st.session_state.proposal
    if proposal is None:
        st.error("没有可用的付款建议。")
        st.stop()

    st.subheader("付款建议")
    col1, col2, col3 = st.columns(3)
    col1.metric("金额", f"{proposal.amount} {proposal.token_id}")
    col2.metric("链", proposal.chain_id)
    col3.metric("验收结果", "已通过 ✅" if proposal.acceptance_passed else "未通过 ❌")

    st.text_input("收款地址", value=proposal.registered_recipient, disabled=True)
    st.text_input("Pact ID", value=proposal.pact_id or "N/A", disabled=True)

    st.subheader("Policy 检查")
    for check in proposal.policy_summary:
        icon = "✅" if check["passed"] else "❌"
        st.markdown(f"{icon} `{check['check_id']}` — {check['reason'][:100]}")

    st.warning(f"⚠️ {proposal.disclaimer}")
    st.divider()

    if not proposal.human_confirmed:
        st.subheader("需要人工确认")
        st.info("请仔细审阅上方的付款建议后再确认。")
        if st.button("✅ 确认付款（仅限本地模拟）", type="primary"):
            proposal.human_confirmed = True
            st.session_state.proposal = proposal
            st.success("确认已记录（仅限本地模拟）。请前往 **Receipt 与审计** 页面。")
            st.rerun()
    else:
        st.success("✅ 人工确认已记录（仅限本地模拟）。")
        st.info("请前往 **Receipt 与审计** 页面查看结算结果。")


# ── Page 5: Receipt & Audit ───────────────────────────────────────────────────
elif page == PAGES[4]:
    st.title("Receipt 与审计")

    if not st.session_state.flow_ran:
        st.warning("请先在**创建任务**页面运行演示流程。")
        st.stop()

    proposal = st.session_state.proposal
    if proposal is None:
        st.warning("请先完成 **Policy 与审批** 步骤。")
        st.stop()

    if not proposal.human_confirmed:
        st.warning("尚未完成人工确认。请前往 **Policy 与审批** 页面。")
        st.stop()

    store = st.session_state.store
    accepted_task = st.session_state.accepted_task
    boundary = st.session_state.boundary

    if st.session_state.settlement_result is None:
        with st.spinner("正在执行本地结算..."):
            result = run_settlement_flow(
                proposal=proposal,
                store=store,
                task=accepted_task,
                mode=BoundaryMode.STUB,
                boundary=boundary,
                simulated_tx_hash="0xdemo-local-simulated-tx",
                simulated_cobo_tx_id="cobo-demo-local-sim",
            )
            st.session_state.settlement_result = result

    result = st.session_state.settlement_result

    if result.final_status == "confirmed":
        st.success("✅ 本地结算：已确认")
    elif result.final_status == "blocked_by_policy":
        st.error(f"❌ 被 Policy 阻断：{result.error}")
        st.stop()
    elif result.final_status in ("failed", "manual_review"):
        st.warning(f"⚠️ 结算状态：{result.final_status}")
    else:
        st.error(f"结算错误：{result.error}")
        st.stop()

    if result.receipt_summary:
        st.subheader("📜 Receipt（本地模拟）")
        r = result.receipt_summary
        col1, col2 = st.columns(2)
        col1.text_input("Receipt ID", value=r["receipt_id"], disabled=True)
        col1.text_input("金额", value=f"{r['amount']} {r['token_id']}", disabled=True)
        col1.text_input("链", value=r["chain_id"], disabled=True)
        col2.text_input("状态", value=r["receipt_status"], disabled=True)
        col2.text_input("Tx Hash", value=r["tx_hash"], disabled=True)

        explorer = r["explorer_url"]
        if "etherscan.io" in explorer:
            st.markdown(f"**Explorer：** [{explorer}]({explorer})")
        else:
            st.info(f"🔬 Explorer：{explorer}")
            st.caption("这是本地模拟 Receipt — 非真实链上交易（local simulation — not a real on-chain tx）。")

    st.divider()
    st.subheader("📌 Phase 0 — 真实 CAW 证据（Sepolia 测试网）")
    st.caption("以下是 Phase 0 验证阶段的真实链上记录，与上方本地模拟 Receipt 无关。")

    p0_tracking = PHASE0_RESULTS / "transaction_tracking_positive.json"
    if p0_tracking.exists():
        p0 = json.loads(p0_tracking.read_text())
        col1, col2 = st.columns(2)
        col1.text_input("真实 Tx Hash", value=p0.get("transaction_hash", "N/A"), disabled=True)
        col1.text_input("状态", value=str(p0.get("tracking_status", "N/A")), disabled=True)
        real_url = p0.get("explorer_url", "")
        if real_url:
            col2.markdown(f"**真实 Explorer：** [{real_url}]({real_url})")

    st.info(
        "**区别说明：** 上方 Phase 0 tx hash 是 Sepolia 测试网上的真实交易。"
        "上方 Receipt 是本次演示生成的**本地模拟**记录，没有真实转账发生。"
    )

    st.divider()
    st.subheader("🔍 审计日志")
    events = store.load_audit_events("demo-task-001")
    st.caption(f"共记录 {len(events)} 条审计事件")
    for e in events:
        with st.expander(f"[{e.event_type}] {e.occurred_at.strftime('%H:%M:%S')}"):
            st.json(e.detail)

    st.divider()
    st.subheader("🔄 CAW Boundary Replay 验证")
    col1, col2 = st.columns(2)
    col1.metric("Replay 一致性", "✅ 是" if result.replay_consistent else "❌ 否")
    col2.metric("授权模式", "CAW_PACT")
    st.caption("Replay 使用 Phase 0 STUB 证据 — 无真实 CAW 网络调用。")
