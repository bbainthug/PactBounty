"""PactBounty Streamlit Demo UI — Judge-Facing CAW Story Dashboard.

Core narrative: AI 验收交付物，人工确认放款，CAW 提供链上 Policy 证据。
No real CAW writes. No new Pact. No real transfer. No API key printed.
"""

import json
import os
from datetime import datetime, timezone
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).parent
SAMPLES = ROOT / "samples" / "reports"
PHASE0_RESULTS = ROOT / "phase0" / "results"

from pactbounty.acceptance.deterministic import AcceptanceConfig
from pactbounty.acceptance.semantic import DIMENSIONS, DimensionResult, SemanticResult
from pactbounty.approval import PaymentProposalError, generate_payment_proposal
from pactbounty.caw.boundary import BoundaryMode, load_boundary
from pactbounty.models import BountyStatus, BountyTask
from pactbounty.orchestrator import AWAITING_HUMAN_APPROVAL, TaskOrchestrator
from pactbounty.settlement_flow import run_settlement_flow
from pactbounty.store import TaskStore

st.set_page_config(
    page_title="PactBounty 演示",
    page_icon="🔐",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown("""<style>
.tagline{font-size:17px;font-weight:600;color:#1d4ed8;background:#eff6ff;
  border-left:4px solid #2563eb;padding:12px 18px;border-radius:6px;margin-bottom:14px;}
.card{background:#fff;border:1px solid #e2e8f0;border-radius:10px;padding:14px 18px;margin-bottom:10px;}
.card-b{background:#eff6ff;border:1px solid #bfdbfe;border-radius:10px;padding:14px 18px;margin-bottom:10px;}
.card-p{background:#faf5ff;border:1px solid #e9d5ff;border-radius:10px;padding:14px 18px;margin-bottom:10px;}
.card-g{background:#f0fdf4;border:1px solid #bbf7d0;border-radius:10px;padding:14px 18px;margin-bottom:10px;}
.card-r{background:#fef2f2;border:1px solid #fecaca;border-radius:10px;padding:14px 18px;margin-bottom:10px;}
.card-y{background:#fffbeb;border:1px solid #fde68a;border-radius:10px;padding:14px 18px;margin-bottom:10px;}
.kv{display:flex;gap:8px;margin:3px 0;}
.kk{color:#64748b;font-size:13px;min-width:135px;flex-shrink:0;}
.kv2{color:#1e293b;font-size:13px;font-family:ui-monospace,monospace;word-break:break-all;}
.bg{background:#dcfce7;color:#16a34a;padding:1px 7px;border-radius:4px;font-size:12px;font-weight:600;}
.br{background:#fee2e2;color:#dc2626;padding:1px 7px;border-radius:4px;font-size:12px;font-weight:600;}
.by{background:#fef9c3;color:#d97706;padding:1px 7px;border-radius:4px;font-size:12px;font-weight:600;}
.bb{background:#dbeafe;color:#1d4ed8;padding:1px 7px;border-radius:4px;font-size:12px;font-weight:600;}
.bp{background:#f3e8ff;color:#7c3aed;padding:1px 7px;border-radius:4px;font-size:12px;font-weight:600;}
.bn{background:#f1f5f9;color:#64748b;padding:1px 7px;border-radius:4px;font-size:12px;font-weight:600;}
.sec{font-size:11px;font-weight:700;text-transform:uppercase;letter-spacing:.08em;
  color:#64748b;margin:10px 0 5px;}
.htitle{font-size:17px;font-weight:700;color:#1e293b;margin-bottom:8px;}
.kv-hi .kv2{color:#1d4ed8;font-weight:700;font-size:14px;}
div.stButton > button[kind="primary"],
div.stButton > button[data-testid="stBaseButton-primary"]{
  background:#2563eb!important;border-color:#2563eb!important;color:#fff!important;
}
div.stButton > button[kind="primary"]:hover,
div.stButton > button[data-testid="stBaseButton-primary"]:hover{
  background:#1d4ed8!important;border-color:#1d4ed8!important;color:#fff!important;
}
input[type="radio"]{accent-color:#2563eb!important;}
</style>""", unsafe_allow_html=True)


# ── Timeline ───────────────────────────────────────────────────────────────────
_STAGES = [
    ("task",          "创建任务",    "#16a34a"),
    ("pact",          "Pact 证据",   "#2563eb"),
    ("v1_fail",       "v1 失败",     "#dc2626"),
    ("feedback",      "AI 反馈",     "#16a34a"),
    ("v2_pass",       "v2 通过",     "#16a34a"),
    ("policy",        "Policy ✓",    "#16a34a"),
    ("human",         "等待人工",    "#d97706"),
    ("local_receipt", "本地 Receipt","#7c3aed"),
    ("caw_evidence",  "真实 CAW 证据","#2563eb"),
]
_GRAY = "#cbd5e1"


def _cur_stage() -> str:
    s = st.session_state
    sr = s.get("settlement_result")
    if sr and getattr(sr, "final_status", None) == "confirmed":
        return "caw_evidence"
    p = s.get("proposal")
    if p and getattr(p, "human_confirmed", False):
        return "local_receipt"
    if p:
        return "human"
    if s.get("flow_ran") and s.get("flow_result"):
        flow = s["flow_result"]
        if flow.v2_report and flow.v2_report.overall_passed:
            return "policy"
        if flow.v2_report:
            return "v2_pass"
        return "v1_fail"
    if s.get("pact_loaded"):
        return "pact"
    return "task"


def render_timeline(current: str) -> None:
    keys = [s[0] for s in _STAGES]
    cur = keys.index(current) if current in keys else 0
    parts = []
    for i, (k, label, color) in enumerate(_STAGES):
        if i < cur:
            dc, tc, fw = color, color, "500"
        elif i == cur:
            dc, tc, fw = color, color, "700"
            label = f"▶ {label}"
        else:
            dc, tc, fw = _GRAY, "#94a3b8", "400"
        shadow = "box-shadow:0 0 0 3px rgba(37,99,235,0.18);" if i == cur else ""
        parts.append(
            f'<span style="display:inline-flex;align-items:center;gap:4px;margin:0 2px;">'
            f'<span style="width:9px;height:9px;border-radius:50%;background:{dc};{shadow}display:inline-block;"></span>'
            f'<span style="font-size:11px;font-weight:{fw};color:{tc};">{label}</span></span>'
        )
        if i < len(_STAGES) - 1:
            parts.append('<span style="color:#e2e8f0;font-size:12px;">›</span>')
    st.markdown(
        '<div style="background:#f8fafc;border:1px solid #e2e8f0;border-radius:8px;'
        'padding:8px 14px;margin-bottom:14px;overflow-x:auto;white-space:nowrap;">'
        + "".join(parts) + "</div>",
        unsafe_allow_html=True,
    )


# ── HTML helpers ───────────────────────────────────────────────────────────────
def _card(body: str, kind: str = "") -> None:
    cls = {"b":"card-b","p":"card-p","g":"card-g","r":"card-r","y":"card-y"}.get(kind,"card")
    st.markdown(f'<div class="{cls}">{body}</div>', unsafe_allow_html=True)

def _kv(k: str, v: str) -> str:
    return f'<div class="kv"><span class="kk">{k}</span><span class="kv2">{v}</span></div>'

def _badge(t: str, k: str = "g") -> str:
    return f'<span class="b{k}">{t}</span>'

def _sec(t: str) -> str:
    return f'<div class="sec">{t}</div>'

def _htitle(t: str) -> str:
    return f'<div class="htitle">{t}</div>'


# ── Session state ──────────────────────────────────────────────────────────────
def _init_state() -> None:
    for k, v in {
        "flow_ran": False, "flow_result": None, "proposal": None,
        "settlement_result": None, "task_obj": None, "accepted_task": None,
        "store_dir": None, "store": None, "boundary": None, "pact_loaded": False,
    }.items():
        if k not in st.session_state:
            st.session_state[k] = v

_init_state()


# ── Semantic mock helpers ──────────────────────────────────────────────────────
def _sem_fail() -> SemanticResult:
    failed = ["mechanism_explanation","protocol_comparison","risk_specificity","factual_conflicts"]
    dims = (
        [DimensionResult(d, False, 0.2,
            f"v1 在 {d.replace('_',' ')} 方面不足：缺乏具体机制描述或协议比较，"
            "与参考资料存在事实偏差。", [])
         for d in failed]
        + [DimensionResult(d, True, 0.85, f"v1 对 {d.replace('_',' ')} 基本充分。")
           for d in DIMENSIONS if d not in failed]
    )
    return SemanticResult("demo-v1", dims, False, "mock-llm", "restaking_brief.md")


def _sem_pass() -> SemanticResult:
    dims = [DimensionResult(d, True, 0.88,
        f"v2 对 {d.replace('_',' ')} 有充分分析，引用参考资料中的关键事实并做了具体说明。")
        for d in DIMENSIONS]
    return SemanticResult("demo-v2", dims, True, "mock-llm", "restaking_brief.md")


# ── Demo flow ──────────────────────────────────────────────────────────────────
def _run_demo_flow() -> None:
    import tempfile
    data_dir = Path(tempfile.mkdtemp(prefix="pactbounty_ui_"))
    store = TaskStore(data_dir=data_dir)
    boundary = load_boundary(mode=BoundaryMode.REPLAY)
    NOW = datetime.now(timezone.utc)
    task = BountyTask(
        task_id="demo-task-001",
        title="Restaking 生态研究报告",
        description="对 EigenLayer、Symbiotic 和 Karak Restaking 协议的综合分析。",
        amount="0.001", token_id="SETH", chain_id="SETH",
        status=BountyStatus.DRAFT, created_at=NOW, updated_at=NOW,
    )
    orch = TaskOrchestrator(store=store, det_config=AcceptanceConfig(), boundary=boundary)
    v1 = (SAMPLES / "demo_v1_report.md").read_text(encoding="utf-8")
    v2 = (SAMPLES / "demo_v2_report.md").read_text(encoding="utf-8")
    flow = orch.run(task, v1, v2,
                    registered_recipient="0x95484b476b20909a4cd7f1dd0e6d18fc888d1cd5",
                    v1_sem=_sem_fail(), v2_sem=_sem_pass())
    st.session_state.update({
        "flow_ran": True, "flow_result": flow, "task_obj": task,
        "accepted_task": store.load_task(task.task_id),
        "store": store, "boundary": boundary, "store_dir": data_dir,
        "proposal": None, "settlement_result": None,
    })


# ── Sidebar ────────────────────────────────────────────────────────────────────
st.sidebar.markdown("## 🔐 PactBounty")
st.sidebar.caption("AI 辅助悬赏结算演示 — Cobo Agentic Wallet 赛道")
PAGES = [
    "1️⃣  创建任务 / Pact 证据",
    "2️⃣  提交交付物",
    "3️⃣  验收报告",
    "4️⃣  Policy 与审批",
    "5️⃣  Receipt 与审计",
]
page = st.sidebar.radio("导航", PAGES)
st.sidebar.divider()
st.sidebar.markdown(
    '<div style="font-size:12px;color:#64748b;line-height:1.8;">'
    "⚠️ <b>演示模式</b><br>所有结算 = 本地模拟<br>"
    "无真实 CAW 写操作<br>不创建新 Pact<br>不发起真实转账</div>",
    unsafe_allow_html=True,
)
try:
    from pactbounty.acceptance.semantic import SemanticConfig as _SC
    _ds_model = os.environ.get('DEEPSEEK_MODEL', 'deepseek-chat')
    _sem_mode = {"deepseek": f"Live LLM ({_ds_model})", "openai": "Live LLM (gpt-4o-mini)"}.get(_SC().provider(), "Mock（离线）")
except Exception:
    _sem_mode = "Mock（离线）"
st.sidebar.caption(f"🤖 语义模式：{_sem_mode}")
st.sidebar.caption("💡 AI 验收 advisory，非最终仲裁")
if st.sidebar.button("🔄 重置演示", use_container_width=True):
    for k in list(st.session_state.keys()):
        del st.session_state[k]
    _init_state()
    st.rerun()

# ── PAGES_START ────────────────────────────────────────────────────────────────

# ── Page 1: 创建任务 / Pact 证据 ──────────────────────────────────────────────
if page == PAGES[0]:
    render_timeline(_cur_stage())
    st.markdown(
        '<div class="tagline">🎯 AI 验收交付物，人工确认放款，CAW 提供链上 Policy 证据。</div>',
        unsafe_allow_html=True,
    )
    st.title("创建任务 / Pact 授权证据")
    st.caption("展示悬赏任务定义与 Phase 0 已完成的 CAW Pact 有限授权证据。本页不创建新 Pact，不调用 CAW 写操作。")

    col1, col2 = st.columns(2)

    with col1:
        _card(
            _sec("任务摘要") +
            _htitle("Restaking 生态研究报告") +
            _kv("报酬", "0.001 SETH") +
            _kv("链 / 代币", "SETH / SETH（Sepolia 测试网）") +
            _kv("收款地址", "0x95484b...1cd5") +
            _kv("参考资料", "reference_docs/restaking_brief.md")
        )
        _card(
            _sec("验收标准") +
            "<ul style='margin:4px 0 0 16px;font-size:13px;color:#1e293b;'>" +
            "<li>原创内容 ≥ 800 字</li>" +
            "<li>必须章节：引言、协议分析、风险分析、结论</li>" +
            "<li>覆盖 ≥ 2 个 Restaking 协议并有实质比较</li>" +
            "<li>≥ 3 个参考来源标注（URL、引文）</li>" +
            "<li>不含占位符（TODO/TBD/FIXME）</li>" +
            "<li>重复行比例 ≤ 15%</li></ul>"
        )

    with col2:
        # Pact evidence card
        pact_status_badge = _badge("active ✅", "g") if st.session_state.get("pact_loaded") else _badge("待载入", "n")
        _card(
            _sec("🔐 CAW Pact 授权证据（Phase 0 REPLAY）") +
            _htitle("有限授权证明卡片") +
            _kv("pact_id", "94981efb-5ab7-47e3-970b-a9177da3f534") +
            _kv("approval_id", "76818b2b-497c-4afb-86b4-f6836c4a7dc0") +
            _kv("状态", pact_status_badge) +
            _kv("链 / 代币", "SETH / SETH") +
            '<div class="kv kv-hi"><span class="kk">max_amount</span><span class="kv2">0.001 SETH（每笔上限）</span></div>' +
            '<div class="kv kv-hi"><span class="kk">tx_count</span><span class="kv2">1（单次授权）</span></div>' +
            _kv("来源", _badge("Phase 0 REPLAY 证据", "b")) +
            "<div style='margin-top:10px;font-size:12px;color:#64748b;'>"
            "⚠️ 此 Pact 为 Phase 0 历史证据。Demo 不创建新 Pact，不调用 CAW 写操作。</div>",
            kind="b",
        )
        if not st.session_state.pact_loaded:
            if st.button("📂 载入 Phase 0 Pact 证据", type="primary", use_container_width=True):
                st.session_state.pact_loaded = True
                st.rerun()
        else:
            st.success("✅ Phase 0 Pact 证据已载入（只读，无 CAW 写操作）")

        _card(
            _sec("安全设计说明") +
            _kv("当前演示模式", _badge("REPLAY（回放 Phase 0 真实证据）", "b")) +
            _kv("安全设计", _badge("Demo 不触发任何链上写操作", "g")) +
            _kv("真实证据来源", _badge("Phase 0 已完成 Sepolia 链上验证", "b")) +
            "<div style='margin-top:8px;font-size:12px;color:#1d4ed8;line-height:1.6;'>"
            "Demo 完全离线可复现，无需 CAW API Key。<br>"
            "真实 CAW 链路和链上 tx hash 见 <b>Receipt 与审计</b> 页面。</div>"
        )

    st.divider()
    if not st.session_state.flow_ran:
        st.info("👆 载入 Pact 证据后，点击下方按钮运行完整演示流程（v1 失败 → AI 反馈 → v2 通过 → Policy → 结算）。")
        if st.button("▶ 运行完整演示流程", type="primary", use_container_width=True):
            with st.spinner("正在运行演示流程（约 2 秒）..."):
                if not st.session_state.pact_loaded:
                    st.session_state.pact_loaded = True
                _run_demo_flow()
            st.success("✅ 演示流程完成。请切换到其他页面查看结果。")
            st.rerun()
    else:
        st.success("✅ 演示流程已运行。请使用左侧导航查看各页详情。")


# ── Page 2: 提交交付物 ─────────────────────────────────────────────────────────
elif page == PAGES[1]:
    render_timeline(_cur_stage())
    st.title("提交交付物")
    st.caption("展示 v1（首次提交，不通过）→ AI 反馈 → v2（修订提交，通过）的完整版本迭代过程。")

    if not st.session_state.flow_ran:
        st.warning("⚠️ 请先在**创建任务 / Pact 证据**页面运行演示流程。")
        st.stop()

    flow = st.session_state.flow_result
    v1_text = (SAMPLES / "demo_v1_report.md").read_text(encoding="utf-8")
    v2_text = (SAMPLES / "demo_v2_report.md").read_text(encoding="utf-8")
    v1_words = len(v1_text.split())
    v2_words = len(v2_text.split())

    # Version history banner
    _card(
        _sec("版本历史") +
        '<div style="display:flex;gap:12px;align-items:center;flex-wrap:wrap;margin-top:4px;">'
        f'<span>{_badge("v1 提交","n")}</span>'
        f'<span style="color:#94a3b8">→</span>'
        f'<span>{_badge("v1 未通过","r")}</span>'
        f'<span style="color:#94a3b8">→</span>'
        f'<span>{_badge("AI 生成 6 条反馈","y")}</span>'
        f'<span style="color:#94a3b8">→</span>'
        f'<span>{_badge("v2 提交","n")}</span>'
        f'<span style="color:#94a3b8">→</span>'
        f'<span>{_badge("v2 通过 ✅","g")}</span>'
        "</div>"
    )

    tab1, tab2 = st.tabs(["📄 v1 — 首次提交（未通过）", "📄 v2 — 修订提交（通过）"])

    with tab1:
        col1, col2, col3 = st.columns(3)
        col1.metric("版本", "v1")
        col2.metric("字数", v1_words, delta=None, help="最低要求：800 字")
        col3.metric("验收结果", "❌ 未通过")

        if flow.v1_report:
            r = flow.v1_report
            c1, c2 = st.columns(2)
            with c1:
                _card(
                    _sec("确定性检查（6 条规则）") +
                    "".join(
                        _kv(
                            ("✅ " if c.passed else "❌ ") + c.rule_id,
                            c.reason[:90]
                        )
                        for c in r.deterministic.checks
                    )
                )
            with c2:
                _card(
                    _sec("语义检查（6 个维度）") +
                    "".join(
                        _kv(
                            ("✅ " if d.passed else "❌ ") + d.dimension.replace("_"," "),
                            f"评分 {d.score:.2f} — " + d.reason[:60]
                        )
                        for d in r.semantic.dimensions
                    )
                )
            if r.feedback and r.feedback.has_feedback:
                st.markdown("**📋 AI 修改反馈（advisory，非最终仲裁）**")
                for i, item in enumerate(r.feedback.items, 1):
                    with st.expander(f"{i}. [{item.source}] {item.rule_or_dimension}"):
                        st.markdown(f"**问题：** {item.problem}")
                        st.markdown(f"**建议：** {item.suggestion}")

        with st.expander("查看 v1 原文"):
            st.text_area("v1 内容", v1_text, height=250, disabled=True)

    with tab2:
        col1, col2, col3 = st.columns(3)
        col1.metric("版本", "v2")
        col2.metric("字数", v2_words, delta=f"+{v2_words - v1_words}")
        col3.metric("验收结果", "✅ 已通过")

        if flow.v2_report:
            r = flow.v2_report
            c1, c2 = st.columns(2)
            with c1:
                _card(
                    _sec("确定性检查（全部通过）") +
                    "".join(
                        _kv("✅ " + c.rule_id, c.reason[:90])
                        for c in r.deterministic.checks
                    ),
                    kind="g",
                )
            with c2:
                _card(
                    _sec("语义检查（全部通过）") +
                    "".join(
                        _kv("✅ " + d.dimension.replace("_"," "),
                            f"评分 {d.score:.2f} — " + d.reason[:60])
                        for d in r.semantic.dimensions
                    ),
                    kind="g",
                )

        if flow.diff_summary:
            diff = flow.diff_summary
            c1, c2, c3 = st.columns(3)
            c1.metric("字数变化", f"+{diff['word_count_delta']}")
            c2.metric("已修复问题", len(diff.get("fixed_issues", [])))
            c3.metric("剩余问题", len(diff.get("remaining_issues", [])))
            if diff.get("fixed_issues"):
                _card(
                    _sec("✅ 已修复问题") +
                    " ".join(_badge(x, "g") for x in diff["fixed_issues"]),
                    kind="g",
                )
            if diff.get("added_sections"):
                _card(
                    _sec("新增章节") +
                    " ".join(_badge(x, "b") for x in diff["added_sections"])
                )

        with st.expander("查看 v2 原文"):
            st.text_area("v2 内容", v2_text, height=250, disabled=True)



# ── Page 3: 验收报告 ───────────────────────────────────────────────────────────
elif page == PAGES[2]:
    render_timeline(_cur_stage())
    st.title("验收报告")
    st.caption("双层验收技术亮点：确定性规则 + LLM 语义分项。AI 结果为 advisory，不是最终仲裁。")

    if not st.session_state.flow_ran:
        st.warning("⚠️ 请先在**创建任务**页面运行演示流程。")
        st.stop()

    flow = st.session_state.flow_result

    # Summary metrics
    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("v1 结果", "❌ 未通过")
    c2.metric("AI 反馈", f"{len(flow.v1_report.feedback.items) if flow.v1_report and flow.v1_report.feedback else 0} 条")
    c3.metric("v2 结果", "✅ 已通过")
    diff_delta = flow.diff_summary.get("word_count_delta", 0) if flow.diff_summary else 0
    c4.metric("字数增量", f"+{diff_delta}")
    c5.metric("最终状态", flow.final_state)

    # Diff banner
    if flow.diff_summary:
        diff = flow.diff_summary
        fixed = diff.get("fixed_issues", [])
        _card(
            _sec("🔁 v1 → v2 版本差异摘要") +
            _kv("字数变化", f"+{diff['word_count_delta']} 字") +
            _kv("已修复问题", " ".join(_badge(x, "g") for x in fixed) if fixed else "—") +
            _kv("剩余问题", str(len(diff.get("remaining_issues", []))) + " 个") +
            _kv("新增章节", " ".join(_badge(x, "b") for x in diff.get("added_sections", [])) or "—"),
            kind="g",
        )

    st.divider()
    # v1 vs v2 side by side
    c1, c2 = st.columns(2)
    with c1:
        st.subheader("v1 — 未通过")
        if flow.v1_report:
            r = flow.v1_report
            _card(
                _sec("确定性检查") +
                "".join(
                    _kv(("✅ " if c.passed else "❌ ") + c.rule_id, c.reason[:80])
                    for c in r.deterministic.checks
                ) +
                _sec("语义检查") +
                "".join(
                    _kv(("✅ " if d.passed else "❌ ") + d.dimension.replace("_"," "),
                        f"{d.score:.2f} — {d.reason[:55]}")
                    for d in r.semantic.dimensions
                ),
                kind="r",
            )

    with c2:
        st.subheader("v2 — 已通过")
        if flow.v2_report:
            r = flow.v2_report
            _card(
                _sec("确定性检查（全通过）") +
                "".join(
                    _kv("✅ " + c.rule_id, c.reason[:80])
                    for c in r.deterministic.checks
                ) +
                _sec("语义检查（全通过）") +
                "".join(
                    _kv("✅ " + d.dimension.replace("_"," "),
                        f"{d.score:.2f} — {d.reason[:55]}")
                    for d in r.semantic.dimensions
                ),
                kind="g",
            )

    st.divider()
    st.subheader("v2 完整验收报告文本")
    if flow.v2_report:
        st.code(flow.v2_report.as_text(), language=None)

    st.divider()
    st.subheader("步骤日志")
    for step in flow.steps:
        icon = "✅" if step.status == "ok" else ("❌" if step.status == "fail" else "⊘")
        st.markdown(f"{icon} **{step.step_name}** — {step.detail}")


# ── Page 4: Policy 与审批 ──────────────────────────────────────────────────────
elif page == PAGES[3]:
    render_timeline(_cur_stage())
    st.title("Policy 与审批")
    st.caption("资金安全闸门：验收通过 ≠ 自动付款。需要通过 8 项 Policy 检查，并由人工确认。")

    if not st.session_state.flow_ran:
        st.warning("⚠️ 请先在**创建任务**页面运行演示流程。")
        st.stop()

    flow = st.session_state.flow_result
    accepted_task = st.session_state.accepted_task
    boundary = st.session_state.boundary

    # Two-layer approval indicator
    _card(
        _sec("两层批准机制") +
        '<div style="display:flex;gap:16px;flex-wrap:wrap;margin-top:4px;">'
        '<div style="flex:1;min-width:200px;">'
        + _badge("第一层：Pact Approval ✅ 已完成","b") +
        '<div style="font-size:12px;color:#1d4ed8;margin-top:4px;">'
        'Phase 0 中人工通过手机 App 授权 Agent 有限能力<br>'
        'pact_id: 94981efb-... · status: active</div></div>'
        '<div style="flex:1;min-width:200px;">'
        + _badge("第二层：Settlement Approval — 当前需要","y") +
        '<div style="font-size:12px;color:#d97706;margin-top:4px;">'
        '确认本次具体付款建议<br>需要人工点击确认，系统不自动放款</div></div>'
        '</div>'
    )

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
        st.error("没有可用的付款建议（v2 未通过？）")
        st.stop()

    # Payment summary
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("建议放款", f"{proposal.suggested_payout or proposal.amount} {proposal.token_id}")
    c2.metric("链", proposal.chain_id)
    c3.metric("验收", "✅ 已通过" if proposal.acceptance_passed else "❌ 未通过")
    c4.metric("Policy", "✅ ALLOWED" if proposal.policy_allowed else "❌ BLOCKED")

    # Milestone-based payout card
    if proposal.payout_ratio and proposal.milestone_breakdown:
        base_amt = st.session_state.accepted_task.amount
        _card(
            _sec("🏁 透明里程碑放款建议（AI Advisory · Human Confirmed · CAW Bounded）") +
            '<div style="font-size:12px;color:#64748b;margin-bottom:10px;">'
            '金额由预先公开的里程碑规则计算，AI 只提供每项是否达标的验收建议，不直接决定金额。</div>'
            '<table style="width:100%;border-collapse:collapse;font-size:13px;">'
            '<tr style="border-bottom:1px solid #e2e8f0;">'
            '<th style="text-align:left;padding:4px 8px;color:#64748b;">里程碑</th>'
            '<th style="text-align:center;padding:4px 8px;color:#64748b;">权重</th>'
            '<th style="text-align:center;padding:4px 8px;color:#64748b;">状态</th>'
            '<th style="text-align:left;padding:4px 8px;color:#64748b;">说明</th></tr>' +
            "".join(
                f'<tr style="border-bottom:1px solid #f1f5f9;">'
                f'<td style="padding:4px 8px;font-weight:500;">{m["label"]}</td>'
                f'<td style="text-align:center;padding:4px 8px;">{float(m["weight"])*100:.0f}%</td>'
                f'<td style="text-align:center;padding:4px 8px;">{"✅" if m["passed"] else "❌"}</td>'
                f'<td style="padding:4px 8px;color:#64748b;font-size:12px;">{str(m.get("reason",""))[:80]}</td></tr>'
                for m in proposal.milestone_breakdown
            ) +
            '</table>'
            '<div style="display:flex;gap:24px;flex-wrap:wrap;margin:12px 0 4px;">'
            f'<div><div style="font-size:11px;color:#64748b;">Base Bounty</div>'
            f'<div style="font-size:16px;font-weight:600;color:#64748b;">{base_amt} {proposal.token_id}</div></div>'
            f'<div><div style="font-size:11px;color:#64748b;">Payout Ratio</div>'
            f'<div style="font-size:22px;font-weight:700;color:#1d4ed8;">{proposal.payout_pct}</div></div>'
            f'<div><div style="font-size:11px;color:#64748b;">Suggested Payout</div>'
            f'<div style="font-size:22px;font-weight:700;color:#16a34a;">{proposal.suggested_payout} {proposal.token_id}</div></div>'
            f'<div><div style="font-size:11px;color:#64748b;">Holdback</div>'
            f'<div style="font-size:18px;font-weight:600;color:#7c3aed;">{proposal.holdback} {proposal.token_id}</div></div>'
            '</div>' +
            _kv("CAW max_amount 边界", f"0.001 SETH（Phase 0 Pact Policy 强制执行，AI 不能越界）") +
            _kv("Human Approval", "Required ✋ — 人工确认后才进入结算") +
            "<div style='margin-top:8px;font-size:12px;color:#64748b;line-height:1.7;'>"
            "⚠️ <b>AI 只判断每项里程碑是否达标，不直接决定金额，不做最终仲裁。</b><br>"
            "Holdback 为未支付部分，不代表退款。</div>",
            kind="b",
        )

    # Three-section policy
    checks = {c["check_id"]: c for c in proposal.policy_summary}

    c1, c2 = st.columns(2)
    with c1:
        section1_ids = ["acceptance_passed", "not_already_settled", "amount_consistent",
                        "recipient_consistent", "chain_token_consistent"]
        _card(
            _sec("① 本地业务 Policy") +
            "".join(
                _kv(("✅ " if checks.get(k,{}).get("passed") else "❌ ") + k,
                    checks.get(k, {}).get("reason","—")[:80])
                for k in section1_ids if k in checks
            ),
            kind="g" if all(checks.get(k,{}).get("passed") for k in section1_ids if k in checks) else "r",
        )

    with c2:
        section2_ids = ["caw_boundary_available", "no_denial_risk"]
        _card(
            _sec("② CAW Pact 预检 + 执行侧证据") +
            "".join(
                _kv(("✅ " if checks.get(k,{}).get("passed") else "❌ ") + k,
                    checks.get(k, {}).get("reason","—")[:80])
                for k in section2_ids if k in checks
            ) +
            _kv("Phase 0 正向转账", _badge("已确认","b")) +
            _kv("Phase 0 denial 证据", _badge("TRANSFER_LIMIT_EXCEEDED","r")) +
            "<div style='font-size:12px;color:#64748b;margin-top:8px;'>"
            "Denial 处理：暂停流程，转人工处理，不自动重试。</div>",
            kind="b",
        )

    st.markdown(
        f'<div style="background:#fffbeb;border:1px solid #fde68a;border-radius:8px;'
        f'padding:10px 14px;font-size:13px;color:#92400e;margin:8px 0;">'
        f"⚠️ {proposal.disclaimer}</div>",
        unsafe_allow_html=True,
    )

    st.divider()
    if not proposal.human_confirmed:
        _card(
            _sec("第二层：Settlement Approval — 等待人工确认") +
            _kv("收款地址", proposal.registered_recipient) +
            _kv("金额", f"{proposal.amount} {proposal.token_id}") +
            _kv("Pact ID", proposal.pact_id or "N/A") +
            "<div style='font-size:13px;color:#d97706;margin-top:10px;'>"
            "点击确认后，系统将创建本地模拟结算 Receipt。不会发起真实转账。</div>",
            kind="y",
        )
        if st.button("✅ 确认付款（仅限本地模拟）", type="primary", use_container_width=True):
            proposal.human_confirmed = True
            st.session_state.proposal = proposal
            st.success("✅ 人工确认已记录（仅限本地模拟）。请前往 **Receipt 与审计** 页面。")
            st.rerun()
    else:
        _card(
            _sec("第二层：Settlement Approval") +
            _badge("✅ 人工确认已记录（仅限本地模拟）", "g") +
            "<div style='font-size:12px;color:#64748b;margin-top:8px;'>"
            "请前往 Receipt 与审计 页面查看结算结果。</div>",
            kind="g",
        )


# ── Page 5: Receipt 与审计 ─────────────────────────────────────────────────────
elif page == PAGES[4]:
    render_timeline(_cur_stage())
    st.title("Receipt 与审计")
    st.caption("双轨展示：上方为本次 demo 本地模拟 Receipt；下方为 Phase 0 真实 CAW 链上证据。两者明确区分。")

    if not st.session_state.flow_ran:
        st.warning("⚠️ 请先在**创建任务**页面运行演示流程。")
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
        with st.spinner("正在创建本地模拟 Receipt..."):
            result = run_settlement_flow(
                proposal=proposal, store=store, task=accepted_task,
                mode=BoundaryMode.STUB, boundary=boundary,
                simulated_tx_hash="0xdemo-local-simulated-tx",
                simulated_cobo_tx_id="cobo-demo-local-sim",
            )
            st.session_state.settlement_result = result

    result = st.session_state.settlement_result

    if result.final_status != "confirmed":
        st.error(f"结算错误：{result.error or result.final_status}")
        st.stop()

    # ── Local simulation receipt ──
    st.markdown(
        '<div style="background:#faf5ff;border:2px solid #a855f7;border-radius:10px;'
        'padding:14px 18px;margin-bottom:16px;">'
        '<div style="font-size:11px;font-weight:700;text-transform:uppercase;letter-spacing:.08em;'
        'color:#7c3aed;margin-bottom:8px;">🟣 本次 Demo — 本地模拟 Receipt</div>'
        '<div style="background:#f3e8ff;border-radius:6px;padding:6px 10px;'
        'font-size:12px;color:#6d28d9;font-weight:600;margin-bottom:10px;">'
        '⚠️ Local simulation — not a real on-chain transaction</div>'
        + (
            _kv("Receipt ID", result.receipt_summary["receipt_id"]) +
            _kv("实付金额（里程碑放款）", f"{result.receipt_summary['amount']} {result.receipt_summary['token_id']}") +
            (
                _kv("里程碑放款说明",
                    f"放款比例 {proposal.payout_pct}，base {st.session_state.accepted_task.amount} {proposal.token_id}，"
                    f"holdback {proposal.holdback} {proposal.token_id}")
                if proposal and proposal.payout_pct else ""
            ) +
            _kv("链", result.receipt_summary["chain_id"]) +
            _kv("状态", _badge("confirmed ✅","g")) +
            _kv("Tx Hash", result.receipt_summary["tx_hash"]) +
            _kv("Explorer", result.receipt_summary["explorer_url"])
            if result.receipt_summary else ""
        ) +
        "</div>",
        unsafe_allow_html=True,
    )

    # ── Phase 0 real CAW evidence ──
    p0_tracking = PHASE0_RESULTS / "transaction_tracking_positive.json"
    p0_pact = PHASE0_RESULTS / "pact_approval_check.json"
    p0_data = json.loads(p0_tracking.read_text()) if p0_tracking.exists() else {}
    real_url = p0_data.get("explorer_url", "")

    st.markdown(
        '<div style="background:#eff6ff;border:2px solid #2563eb;border-radius:10px;'
        'padding:14px 18px;margin-bottom:16px;">'
        '<div style="font-size:11px;font-weight:700;text-transform:uppercase;letter-spacing:.08em;'
        'color:#1d4ed8;margin-bottom:8px;">🔵 Phase 0 — 真实 CAW 链上证据（Sepolia 测试网，历史记录）</div>'
        '<div style="background:#dbeafe;border-radius:6px;padding:6px 10px;'
        'font-size:12px;color:#1d4ed8;font-weight:600;margin-bottom:10px;">'
        '✅ 真实 Sepolia 链上交易 — Phase 0 验证记录，非本次 demo 新发起</div>'
        + _sec("异步证据链：request_id → cobo_tx_id → tx_hash → confirmed")
        + '<div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap;margin:6px 0 10px;">'
        + _badge("request_id: pactbounty-phase0-positive-001","b")
        + '<span style="color:#94a3b8">→</span>'
        + _badge("cobo_tx: 2bfe5431-...","b")
        + '<span style="color:#94a3b8">→</span>'
        + _badge("tx_hash: 0xb684d1...","b")
        + '<span style="color:#94a3b8">→</span>'
        + _badge("confirmed ✅","g")
        + '</div>'
        + _kv("真实 Tx Hash", p0_data.get("transaction_hash","N/A"))
        + _kv("block", "11007701")
        + _kv("状态", _badge(str(p0_data.get("tracking_status","—")),"g"))
        + _kv("金额", f"{p0_data.get('amount','—')} {p0_data.get('token_id','')}")
        + _kv("链", p0_data.get("chain_id","—"))
        + "</div>",
        unsafe_allow_html=True,
    )
    if real_url:
        st.markdown(f"🔗 **真实 Etherscan：** [{real_url}]({real_url})")

    st.info(
        "**区别说明：** 上方紫色区域是本次演示生成的本地模拟 Receipt，没有真实转账发生。"
        "下方蓝色区域是 Phase 0 在 Sepolia 测试网上的真实 CAW 交易记录（block 11007701）。"
    )

    st.divider()
    c1, c2 = st.columns(2)
    c1.metric("Replay 一致性", "✅ 是" if result.replay_consistent else "❌ 否")
    c2.metric("授权模式", "CAW_PACT（Phase 0 REPLAY 证据）")
    st.caption("业务流程使用 Phase 0 真实 Pact 证据（只读 REPLAY），本次结算为本地模拟，无真实 CAW 网络写操作。")

    st.divider()
    st.subheader("🔍 审计日志")
    events = store.load_audit_events("demo-task-001")
    st.caption(f"共记录 {len(events)} 条审计事件（覆盖完整任务生命周期）")
    for e in events:
        with st.expander(f"[{e.event_type}] {e.occurred_at.strftime('%H:%M:%S')}"):
            st.json(e.detail)
