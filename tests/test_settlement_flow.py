"""Tests for settlement flow (post-human-confirmation)."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

import pytest

from pactbounty.acceptance.semantic import DIMENSIONS, DimensionResult, SemanticResult
from pactbounty.acceptance.report import generate_report
from pactbounty.approval import PaymentProposal, generate_payment_proposal
from pactbounty.caw.boundary import BoundaryMode, load_boundary
from pactbounty.models import BountyStatus, BountyTask
from pactbounty.settlement_flow import run_settlement_flow
from pactbounty.store import TaskStore

NOW = datetime.now(timezone.utc)
SAMPLES = Path(__file__).parent.parent / "samples" / "reports"
PHASE0 = Path(__file__).parent.parent / "phase0" / "results"


def _task():
    return BountyTask(
        task_id="task-001",
        title="Restaking Report",
        description="Test",
        amount="0.001",
        token_id="SETH",
        chain_id="SETH",
        status=BountyStatus.ACCEPTED,
        created_at=NOW,
        updated_at=NOW,
    )


def _sem_pass():
    dims = [DimensionResult(d, True, 0.9, f"pass:{d}") for d in DIMENSIONS]
    return SemanticResult("task-001-v2", dims, True, "mock", "brief.md")


def _proposal(confirmed: bool = True) -> PaymentProposal:
    text = (SAMPLES / "demo_v2_report.md").read_text(encoding="utf-8")
    report = generate_report("task-001-v2", "v2", text, semantic_result=_sem_pass())
    boundary = load_boundary(mode=BoundaryMode.STUB)
    p = generate_payment_proposal(
        task=_task(),
        acceptance_report=report,
        registered_recipient="0xRecipient",
        boundary=boundary,
    )
    p.human_confirmed = confirmed
    return p


def _store(tmp_path: Path) -> TaskStore:
    import json
    store = TaskStore(data_dir=tmp_path)
    task_dir = tmp_path / "tasks" / "task-001"
    task_dir.mkdir(parents=True)
    t = _task()
    (task_dir / "task.json").write_text(json.dumps(t.model_dump(mode="json"), default=str))
    return store


# ---------------------------------------------------------------------------
# Confirmed path
# ---------------------------------------------------------------------------

def test_confirmed_path_returns_confirmed(tmp_path):
    result = run_settlement_flow(
        proposal=_proposal(confirmed=True),
        store=_store(tmp_path),
        mode=BoundaryMode.STUB,
        boundary=load_boundary(mode=BoundaryMode.STUB),
        simulated_tx_hash="0xtest-hash",
        simulated_cobo_tx_id="cobo-test-id",
    )
    assert result.final_status == "confirmed"


def test_confirmed_path_has_receipt(tmp_path):
    result = run_settlement_flow(
        proposal=_proposal(confirmed=True),
        store=_store(tmp_path),
        mode=BoundaryMode.STUB,
        boundary=load_boundary(mode=BoundaryMode.STUB),
        simulated_tx_hash="0xtest-hash",
    )
    assert result.receipt_summary is not None
    assert result.receipt_summary["tx_hash"] == "0xtest-hash"
    # amount is quality-adjusted suggested payout (≤ 0.001)
    from decimal import Decimal
    assert Decimal(result.receipt_summary["amount"]) <= Decimal("0.001")
    assert Decimal(result.receipt_summary["amount"]) > Decimal("0")


def test_confirmed_path_replay_consistent(tmp_path):
    result = run_settlement_flow(
        proposal=_proposal(confirmed=True),
        store=_store(tmp_path),
        mode=BoundaryMode.STUB,
        boundary=load_boundary(mode=BoundaryMode.STUB),
    )
    assert result.replay_consistent


def test_confirmed_path_has_audit_events(tmp_path):
    result = run_settlement_flow(
        proposal=_proposal(confirmed=True),
        store=_store(tmp_path),
        mode=BoundaryMode.STUB,
        boundary=load_boundary(mode=BoundaryMode.STUB),
    )
    assert len(result.audit_events) > 0
    event_types = {e["event_type"] for e in result.audit_events}
    assert "settlement_intent_created" in event_types
    assert "settlement_confirmed" in event_types


# ---------------------------------------------------------------------------
# Not confirmed
# ---------------------------------------------------------------------------

def test_blocks_when_not_confirmed(tmp_path):
    result = run_settlement_flow(
        proposal=_proposal(confirmed=False),
        store=_store(tmp_path),
        mode=BoundaryMode.STUB,
        boundary=load_boundary(mode=BoundaryMode.STUB),
    )
    assert result.final_status == "blocked_no_confirmation"
    assert result.error


# ---------------------------------------------------------------------------
# Idempotency
# ---------------------------------------------------------------------------

def test_duplicate_settlement_blocked(tmp_path):
    boundary = load_boundary(mode=BoundaryMode.STUB)
    store = _store(tmp_path)
    run_settlement_flow(
        proposal=_proposal(confirmed=True),
        store=store,
        mode=BoundaryMode.STUB,
        boundary=boundary,
        simulated_tx_hash="0xhash-1",
    )
    result2 = run_settlement_flow(
        proposal=_proposal(confirmed=True),
        store=store,
        mode=BoundaryMode.STUB,
        boundary=boundary,
        simulated_tx_hash="0xhash-2",
    )
    assert result2.final_status == "duplicate_blocked"


# ---------------------------------------------------------------------------
# Failure path
# ---------------------------------------------------------------------------

def test_failure_path(tmp_path):
    result = run_settlement_flow(
        proposal=_proposal(confirmed=True),
        store=_store(tmp_path),
        mode=BoundaryMode.STUB,
        boundary=load_boundary(mode=BoundaryMode.STUB),
        simulate_failure=True,
    )
    assert result.final_status == "failed"
    assert result.receipt_summary is None


def test_failure_audit_event(tmp_path):
    result = run_settlement_flow(
        proposal=_proposal(confirmed=True),
        store=_store(tmp_path),
        mode=BoundaryMode.STUB,
        boundary=load_boundary(mode=BoundaryMode.STUB),
        simulate_failure=True,
    )
    event_types = {e["event_type"] for e in result.audit_events}
    assert "settlement_failed" in event_types


# ---------------------------------------------------------------------------
# Manual review path
# ---------------------------------------------------------------------------

def test_manual_review_path(tmp_path):
    result = run_settlement_flow(
        proposal=_proposal(confirmed=True),
        store=_store(tmp_path),
        mode=BoundaryMode.STUB,
        boundary=load_boundary(mode=BoundaryMode.STUB),
        simulate_manual_review=True,
    )
    assert result.final_status == "manual_review"
    assert result.receipt_summary is None


def test_manual_review_audit_event(tmp_path):
    result = run_settlement_flow(
        proposal=_proposal(confirmed=True),
        store=_store(tmp_path),
        mode=BoundaryMode.STUB,
        boundary=load_boundary(mode=BoundaryMode.STUB),
        simulate_manual_review=True,
    )
    event_types = {e["event_type"] for e in result.audit_events}
    assert "settlement_manual_review" in event_types


# ---------------------------------------------------------------------------
# Replay with Phase 0 evidence
# ---------------------------------------------------------------------------

def test_replay_mode_uses_phase0_evidence(tmp_path):
    result = run_settlement_flow(
        proposal=_proposal(confirmed=True),
        store=_store(tmp_path),
        mode=BoundaryMode.REPLAY,
        results_dir=PHASE0,
    )
    assert result.final_status == "confirmed"
    assert result.replay_consistent


# ---------------------------------------------------------------------------
# Summary
# ---------------------------------------------------------------------------

def test_settlement_blocked_by_policy_when_task_settled(tmp_path):
    """A SETTLED task must be blocked by policy gate before settlement."""
    from pactbounty.models import BountyStatus
    # Make a task that's already SETTLED
    settled_task = BountyTask(
        task_id="task-001",
        title="Restaking Report",
        description="Test",
        amount="0.001",
        token_id="SETH",
        chain_id="SETH",
        status=BountyStatus.SETTLED,
        created_at=NOW,
        updated_at=NOW,
    )
    result = run_settlement_flow(
        proposal=_proposal(confirmed=True),
        store=_store(tmp_path),
        task=settled_task,
        mode=BoundaryMode.STUB,
        boundary=load_boundary(mode=BoundaryMode.STUB),
    )
    assert result.final_status == "blocked_by_policy"
    assert result.receipt_summary is None
    assert "policy" in result.error.lower()


def test_simulated_receipt_has_no_real_explorer_url(tmp_path):
    """Simulated tx hash must not produce a real Etherscan explorer URL."""
    result = run_settlement_flow(
        proposal=_proposal(confirmed=True),
        store=_store(tmp_path),
        mode=BoundaryMode.STUB,
        boundary=load_boundary(mode=BoundaryMode.STUB),
        simulated_tx_hash="0xsimulated-test-hash",
    )
    assert result.final_status == "confirmed"
    explorer = result.receipt_summary["explorer_url"]
    assert "etherscan.io" not in explorer
    assert "simulation" in explorer.lower() or "local" in explorer.lower()


def test_replay_mode_uses_real_explorer_url(tmp_path):
    """Phase 0 replay with real tx hash should show real Etherscan URL."""
    result = run_settlement_flow(
        proposal=_proposal(confirmed=True),
        store=_store(tmp_path),
        mode=BoundaryMode.REPLAY,
        results_dir=PHASE0,
    )
    assert result.final_status == "confirmed"
    explorer = result.receipt_summary["explorer_url"]
    assert "etherscan.io" in explorer


def test_policy_allowed_not_blocked_in_proposal():
    """After acceptance passes, proposal must show policy_allowed=True."""
    proposal = _proposal(confirmed=False)
    assert proposal.policy_allowed is True
    assert proposal.human_confirmed is False


def test_summary_serialisable(tmp_path):
    import json
    result = run_settlement_flow(
        proposal=_proposal(confirmed=True),
        store=_store(tmp_path),
        mode=BoundaryMode.STUB,
        boundary=load_boundary(mode=BoundaryMode.STUB),
    )
    json.dumps(result.summary(), default=str)
    json.dumps(result.summary(), default=str)
