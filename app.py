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
    page_title="PactBounty Demo",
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
st.sidebar.caption("AI-assisted bounty settlement — Cobo Agentic Wallet track")

PAGES = [
    "1️⃣  Create Task",
    "2️⃣  Submit Deliverable",
    "3️⃣  Acceptance Report",
    "4️⃣  Policy & Approval",
    "5️⃣  Receipt & Audit",
]
page = st.sidebar.radio("Navigation", PAGES)

st.sidebar.divider()
st.sidebar.caption(
    "⚠️ Demo mode — all settlements are **local simulation only**.  \n"
    "No real CAW writes · No new Pact · No real transfer."
)

if st.sidebar.button("🔄 Reset Demo", use_container_width=True):
    for k in list(st.session_state.keys()):
        del st.session_state[k]
    _init_state()
    st.rerun()


# ── Page 1: Create Task ───────────────────────────────────────────────────────
if page == PAGES[0]:
    st.title("Create Bounty Task")
    st.info("This page shows the fixed demo task. In production, a task poster would fill in these details.")

    col1, col2 = st.columns(2)
    with col1:
        st.subheader("Task Details")
        st.text_input("Task Title", value="Restaking Ecosystem Research Report", disabled=True)
        st.text_area("Description",
                     value="Comprehensive analysis of EigenLayer, Symbiotic, and Karak restaking protocols.",
                     disabled=True, height=80)
        st.text_input("Recipient Address", value="0x95484b476b20909a4cd7f1dd0e6d18fc888d1cd5", disabled=True)

    with col2:
        st.subheader("Payment Terms")
        st.text_input("Amount", value="0.001", disabled=True)
        st.text_input("Token", value="SETH (Sepolia testnet)", disabled=True)
        st.text_input("Chain", value="SETH", disabled=True)

    st.divider()
    st.subheader("Acceptance Criteria")
    criteria = [
        "Minimum 800 words of original content",
        "Required sections: Introduction, Protocol, Risk Analysis, Conclusion",
        "At least 2 restaking protocols covered with substantive comparison",
        "At least 3 reference indicators (URLs, citations)",
        "No placeholder content (TODO, TBD, FIXME)",
        "No duplicate stuffing (≤15% duplicate lines)",
    ]
    for c in criteria:
        st.markdown(f"- {c}")

    st.divider()
    if not st.session_state.flow_ran:
        if st.button("▶ Run Full Demo Flow", type="primary", use_container_width=True):
            with st.spinner("Running demo flow (v1 fail → feedback → v2 pass)..."):
                _run_demo_flow()
            st.success("Demo flow complete. Navigate to other pages to explore results.")
    else:
        st.success("✅ Demo flow already running. Navigate to other pages.")


# ── Page 2: Submit Deliverable ────────────────────────────────────────────────
elif page == PAGES[1]:
    st.title("Submit Deliverable")

    if not st.session_state.flow_ran:
        st.warning("Run the demo flow first on **Create Task** page.")
        st.stop()

    flow = st.session_state.flow_result
    tab1, tab2 = st.tabs(["📄 v1 (First Submission)", "📄 v2 (Revised Submission)"])

    with tab1:
        st.subheader("v1 — First Submission")
        v1_text = (SAMPLES / "demo_v1_report.md").read_text(encoding="utf-8")
        st.text_area("Content", v1_text, height=300, disabled=True)
        st.metric("Word Count", len(v1_text.split()))

        if flow.v1_report:
            r = flow.v1_report
            status = "❌ FAILED" if not r.overall_passed else "✅ PASSED"
            st.subheader(f"Acceptance Result: {status}")

            col1, col2 = st.columns(2)
            with col1:
                st.markdown("**Deterministic Checks**")
                for c in r.deterministic.checks:
                    icon = "✅" if c.passed else "❌"
                    st.markdown(f"{icon} `{c.rule_id}` — {c.reason[:80]}")

            with col2:
                st.markdown("**Semantic Checks**")
                for d in r.semantic.dimensions:
                    icon = "✅" if d.passed else "❌"
                    st.markdown(f"{icon} `{d.dimension}` (score: {d.score:.2f})")

            if r.feedback and r.feedback.has_feedback:
                st.subheader("📋 Revision Feedback")
                for i, item in enumerate(r.feedback.items, 1):
                    with st.expander(f"{i}. [{item.source}] {item.rule_or_dimension}"):
                        st.markdown(f"**Problem:** {item.problem}")
                        st.markdown(f"**Suggestion:** {item.suggestion}")

    with tab2:
        st.subheader("v2 — Revised Submission")
        v2_text = (SAMPLES / "demo_v2_report.md").read_text(encoding="utf-8")
        st.text_area("Content", v2_text, height=300, disabled=True)
        st.metric("Word Count", len(v2_text.split()))

        if flow.v2_report:
            r = flow.v2_report
            status = "✅ PASSED" if r.overall_passed else "❌ FAILED"
            st.subheader(f"Acceptance Result: {status}")

            col1, col2 = st.columns(2)
            with col1:
                st.markdown("**Deterministic Checks**")
                for c in r.deterministic.checks:
                    icon = "✅" if c.passed else "❌"
                    st.markdown(f"{icon} `{c.rule_id}` — {c.reason[:80]}")

            with col2:
                st.markdown("**Semantic Checks**")
                for d in r.semantic.dimensions:
                    icon = "✅" if d.passed else "❌"
                    st.markdown(f"{icon} `{d.dimension}` (score: {d.score:.2f})")

        if flow.diff_summary:
            st.subheader("📊 v1 → v2 Diff")
            diff = flow.diff_summary
            col1, col2, col3 = st.columns(3)
            col1.metric("Word Count Δ", f"+{diff['word_count_delta']}")
            col2.metric("Fixed Issues", len(diff.get("fixed_issues", [])))
            col3.metric("Remaining Issues", len(diff.get("remaining_issues", [])))

            if diff.get("fixed_issues"):
                st.markdown("**Fixed:** " + ", ".join(f"`{x}`" for x in diff["fixed_issues"]))
            if diff.get("added_sections"):
                st.markdown("**Added sections:** " + ", ".join(diff["added_sections"]))


# ── Page 3: Acceptance Report ─────────────────────────────────────────────────
elif page == PAGES[2]:
    st.title("Acceptance Report")

    if not st.session_state.flow_ran:
        st.warning("Run the demo flow first on **Create Task** page.")
        st.stop()

    flow = st.session_state.flow_result
    st.info(f"Final flow state: **{flow.final_state}**")

    col1, col2 = st.columns(2)
    with col1:
        st.metric("v1 Result", "FAIL ❌" if not flow.v1_report.overall_passed else "PASS ✅")
    with col2:
        st.metric("v2 Result", "PASS ✅" if flow.v2_report.overall_passed else "FAIL ❌")

    st.subheader("v2 Full Acceptance Report")
    if flow.v2_report:
        report_text = flow.v2_report.as_text()
        st.code(report_text, language=None)

    st.subheader("Step Log")
    for step in flow.steps:
        icon = "✅" if step.status == "ok" else ("❌" if step.status == "fail" else "⊘")
        st.markdown(f"{icon} **{step.step_name}** — {step.detail}")


# ── Page 4: Policy & Approval ─────────────────────────────────────────────────
elif page == PAGES[3]:
    st.title("Policy & Approval")

    if not st.session_state.flow_ran:
        st.warning("Run the demo flow first on **Create Task** page.")
        st.stop()

    flow = st.session_state.flow_result
    accepted_task = st.session_state.accepted_task
    boundary = st.session_state.boundary

    if flow.final_state != AWAITING_HUMAN_APPROVAL and flow.final_state != "v2_failed":
        st.error(f"Unexpected flow state: {flow.final_state}")
        st.stop()

    # Generate proposal if not yet done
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
            st.error(f"Cannot generate proposal: {e}")
            st.stop()

    proposal = st.session_state.proposal
    if proposal is None:
        st.error("No proposal available.")
        st.stop()

    st.subheader("Payment Proposal")
    col1, col2, col3 = st.columns(3)
    col1.metric("Amount", f"{proposal.amount} {proposal.token_id}")
    col2.metric("Chain", proposal.chain_id)
    col3.metric("Acceptance", "PASS ✅" if proposal.acceptance_passed else "FAIL ❌")

    st.text_input("Recipient Address", value=proposal.registered_recipient, disabled=True)
    st.text_input("Pact ID", value=proposal.pact_id or "N/A", disabled=True)

    st.subheader("Policy Checks")
    for check in proposal.policy_summary:
        icon = "✅" if check["passed"] else "❌"
        st.markdown(f"{icon} `{check['check_id']}` — {check['reason'][:100]}")

    st.warning(f"⚠️ {proposal.disclaimer}")
    st.divider()

    if not proposal.human_confirmed:
        st.subheader("Human Confirmation Required")
        st.info("Review the payment proposal above carefully before confirming.")
        if st.button("✅ Confirm Payment (Local Simulation Only)", type="primary"):
            proposal.human_confirmed = True
            st.session_state.proposal = proposal
            st.success("Confirmation recorded (local simulation only). Proceed to **Receipt & Audit**.")
            st.rerun()
    else:
        st.success("✅ Human confirmation recorded (local simulation only).")
        st.info("Settlement available on the **Receipt & Audit** page.")


# ── Page 5: Receipt & Audit ───────────────────────────────────────────────────
elif page == PAGES[4]:
    st.title("Receipt & Audit")

    if not st.session_state.flow_ran:
        st.warning("Run the demo flow first on **Create Task** page.")
        st.stop()

    proposal = st.session_state.proposal
    if proposal is None:
        st.warning("Complete the **Policy & Approval** step first.")
        st.stop()

    if not proposal.human_confirmed:
        st.warning("Human confirmation not yet given. Go to **Policy & Approval**.")
        st.stop()

    store = st.session_state.store
    accepted_task = st.session_state.accepted_task
    boundary = st.session_state.boundary

    # Run settlement if not yet done
    if st.session_state.settlement_result is None:
        with st.spinner("Running local settlement..."):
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

    # Settlement status banner
    if result.final_status == "confirmed":
        st.success("✅ Local settlement: CONFIRMED")
    elif result.final_status == "blocked_by_policy":
        st.error(f"❌ Blocked by policy: {result.error}")
        st.stop()
    elif result.final_status in ("failed", "manual_review"):
        st.warning(f"⚠️ Settlement status: {result.final_status}")
    else:
        st.error(f"Settlement error: {result.error}")
        st.stop()

    # Receipt
    if result.receipt_summary:
        st.subheader("📜 Receipt")
        r = result.receipt_summary
        col1, col2 = st.columns(2)
        col1.text_input("Receipt ID", value=r["receipt_id"], disabled=True)
        col1.text_input("Amount", value=f"{r['amount']} {r['token_id']}", disabled=True)
        col1.text_input("Chain", value=r["chain_id"], disabled=True)
        col2.text_input("Status", value=r["receipt_status"], disabled=True)
        col2.text_input("Tx Hash", value=r["tx_hash"], disabled=True)

        explorer = r["explorer_url"]
        if "etherscan.io" in explorer:
            st.markdown(f"**Explorer:** [{explorer}]({explorer})")
        else:
            st.info(f"🔬 Explorer: {explorer}")
            st.caption("This is a local simulation receipt — not a real on-chain transaction.")

    # Phase 0 real evidence
    st.divider()
    st.subheader("📌 Phase 0 — Real CAW Evidence (Sepolia Testnet)")
    st.caption("These are the actual on-chain records from Phase 0 verification.")

    p0_tracking = PHASE0_RESULTS / "transaction_tracking_positive.json"
    if p0_tracking.exists():
        p0 = json.loads(p0_tracking.read_text())
        col1, col2 = st.columns(2)
        col1.text_input("Real Tx Hash", value=p0.get("transaction_hash", "N/A"), disabled=True)
        col1.text_input("Status", value=str(p0.get("tracking_status", "N/A")), disabled=True)
        real_url = p0.get("explorer_url", "")
        if real_url:
            col2.markdown(f"**Real Explorer:** [{real_url}]({real_url})")

    st.info(
        "**Distinction:** Phase 0 tx hash above is a real Sepolia testnet transaction. "
        "The receipt above is a **local simulation** generated by this demo — no real transfer occurred."
    )

    # Audit log
    st.divider()
    st.subheader("🔍 Audit Log")
    events = store.load_audit_events("demo-task-001")
    st.caption(f"{len(events)} audit events recorded")
    for e in events:
        with st.expander(f"[{e.event_type}] {e.occurred_at.strftime('%H:%M:%S')}"):
            st.json(e.detail)

    # Replay status
    st.divider()
    st.subheader("🔄 CAW Boundary Replay")
    col1, col2 = st.columns(2)
    col1.metric("Replay Consistent", "✅ Yes" if result.replay_consistent else "❌ No")
    col2.metric("Authorization Mode", "CAW_PACT")
    st.caption("Replay uses Phase 0 STUB evidence — no real CAW network call.")
