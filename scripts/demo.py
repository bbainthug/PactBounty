#!/usr/bin/env python3
"""PactBounty end-to-end demo script.

Runs the full local flow offline:
  Task created → v1 submitted → acceptance fails → feedback →
  v2 submitted → acceptance passes → payment proposal → human confirms →
  local settlement → receipt → audit log

No real CAW writes. No new Pact. No real transfer. No Streamlit.
API key is never printed.

Usage:
    .venv/bin/python scripts/demo.py
"""

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

# Ensure src/ is on path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from pactbounty.acceptance.deterministic import AcceptanceConfig
from pactbounty.acceptance.semantic import DIMENSIONS, DimensionResult, SemanticResult
from pactbounty.approval import generate_payment_proposal
from pactbounty.caw.boundary import BoundaryMode, load_boundary
from pactbounty.models import BountyStatus, BountyTask
from pactbounty.orchestrator import AWAITING_HUMAN_APPROVAL, TaskOrchestrator
from pactbounty.settlement_flow import run_settlement_flow
from pactbounty.store import TaskStore

NOW = datetime.now(timezone.utc)
SAMPLES = Path(__file__).parent.parent / "samples" / "reports"

# ── Helpers ──────────────────────────────────────────────────────────────────

def _sep(title: str = "") -> None:
    if title:
        print(f"\n{'─' * 64}")
        print(f"  {title}")
        print('─' * 64)
    else:
        print('─' * 64)


def _sem_pass() -> SemanticResult:
    dims = [DimensionResult(d, True, 0.9, f"Semantic check {d} passed.") for d in DIMENSIONS]
    return SemanticResult("demo", dims, True, "mock", "restaking_brief.md")


def _sem_fail() -> SemanticResult:
    failed = ["mechanism_explanation", "protocol_comparison",
              "risk_specificity", "factual_conflicts"]
    dims = (
        [DimensionResult(d, False, 0.2, f"Semantic check {d} failed.", [f"evidence:{d}"])
         for d in failed]
        + [DimensionResult(d, True, 0.9, f"Semantic check {d} passed.")
           for d in DIMENSIONS if d not in failed]
    )
    return SemanticResult("demo", dims, False, "mock", "restaking_brief.md")


# ── Main ─────────────────────────────────────────────────────────────────────

def main() -> None:
    print()
    print("=" * 64)
    print("  PactBounty — End-to-End Local Demo")
    print("  [No real CAW writes | No new Pact | No real transfer]")
    print("=" * 64)

    # --- Setup ---
    import tempfile
    data_dir = Path(tempfile.mkdtemp(prefix="pactbounty_demo_"))
    store = TaskStore(data_dir=data_dir)
    boundary = load_boundary(mode=BoundaryMode.STUB)

    task = BountyTask(
        task_id="demo-task-001",
        title="Restaking Ecosystem Research Report",
        description="Comprehensive analysis of EigenLayer, Symbiotic, and Karak.",
        amount="0.001",
        token_id="SETH",
        chain_id="SETH",
        status=BountyStatus.DRAFT,
        created_at=NOW,
        updated_at=NOW,
    )
    registered_recipient = "0x95484b476b20909a4cd7f1dd0e6d18fc888d1cd5"

    v1_text = (SAMPLES / "demo_v1_report.md").read_text(encoding="utf-8")
    v2_text = (SAMPLES / "demo_v2_report.md").read_text(encoding="utf-8")

    _sep("STEP 1–13: Task Flow Orchestration")

    orchestrator = TaskOrchestrator(
        store=store,
        det_config=AcceptanceConfig(),
        boundary=boundary,
    )
    flow = orchestrator.run(
        task=task,
        v1_text=v1_text,
        v2_text=v2_text,
        registered_recipient=registered_recipient,
        v1_sem=_sem_fail(),
        v2_sem=_sem_pass(),
    )

    print(f"\nFlow final state : {flow.final_state}")
    for step in flow.steps:
        mark = "✓" if step.status == "ok" else ("✗" if step.status == "fail" else "⊘")
        print(f"  {mark} {step.step_name:30s} {step.detail[:60]}")

    assert flow.final_state == AWAITING_HUMAN_APPROVAL, (
        f"Expected awaiting_human_approval, got {flow.final_state}. "
        f"Error: {flow.error}"
    )

    # Load the updated task (status=ACCEPTED after flow)
    accepted_task = store.load_task(task.task_id)

    _sep("STEP 14: Generate Payment Proposal")

    proposal = generate_payment_proposal(
        task=accepted_task,
        acceptance_report=flow.v2_report,
        registered_recipient=registered_recipient,
        boundary=boundary,
    )
    print(proposal.as_text())

    _sep("STEP 15: Human Confirmation (simulated)")

    proposal.human_confirmed = True
    print("  [DEMO] Human confirmation recorded (local simulation only).")
    print("  [DEMO] No real CAW write. No real transfer.")

    _sep("STEP 16: Local Settlement")

    settlement = run_settlement_flow(
        proposal=proposal,
        store=store,
        task=accepted_task,
        mode=BoundaryMode.STUB,
        boundary=boundary,
        simulated_tx_hash="0xdemo-tx-hash-local-only",
        simulated_cobo_tx_id="cobo-demo-tx-id",
    )

    print(f"\n  Settlement status : {settlement.final_status}")
    if settlement.receipt_summary:
        r = settlement.receipt_summary
        print(f"  Receipt tx_hash   : {r['tx_hash']}")
        print(f"  Amount            : {r['amount']} {r['token_id']}")
        print(f"  Explorer URL      : {r['explorer_url']}")
    print(f"  Replay consistent : {settlement.replay_consistent}")

    _sep("STEP 17: Audit Log")

    events = store.load_audit_events(task.task_id)
    print(f"\n  {len(events)} audit event(s) recorded:")
    for e in events:
        print(f"    [{e.event_type}]")

    _sep("SUMMARY")
    print()
    print(f"  v1 acceptance  : {'PASS' if flow.v1_report.overall_passed else 'FAIL'}")
    print(f"  v2 acceptance  : {'PASS' if flow.v2_report.overall_passed else 'FAIL'}")
    print(f"  Flow state     : {flow.final_state}")
    print(f"  Settlement     : {settlement.final_status}")
    print(f"  Receipt        : {'present' if settlement.receipt_summary else 'none'}")
    print(f"  Audit events   : {len(events)}")
    print(f"  Data dir       : {data_dir}  (temp, not committed)")
    print()
    print("  [DEMO COMPLETE]")
    print("  No real CAW writes | No new Pact | No real transfer | No API key printed")
    _sep()


if __name__ == "__main__":
    main()
