"""Tests for task flow orchestration."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

import pytest

from pactbounty.acceptance.deterministic import AcceptanceConfig
from pactbounty.acceptance.semantic import DIMENSIONS, DimensionResult, SemanticResult
from pactbounty.caw.boundary import BoundaryMode, load_boundary
from pactbounty.models import BountyStatus, BountyTask
from pactbounty.orchestrator import AWAITING_HUMAN_APPROVAL, TaskOrchestrator
from pactbounty.store import TaskStore

NOW = datetime.now(timezone.utc)
SAMPLES = Path(__file__).parent.parent / "samples" / "reports"


def _store(tmp_path: Path) -> TaskStore:
    return TaskStore(data_dir=tmp_path)


def _task(task_id: str = "task-001") -> BountyTask:
    return BountyTask(
        task_id=task_id,
        title="Restaking Report",
        description="Test task",
        amount="0.001",
        token_id="SETH",
        chain_id="SETH",
        status=BountyStatus.DRAFT,
        created_at=NOW,
        updated_at=NOW,
    )


def _sem_pass() -> SemanticResult:
    dims = [DimensionResult(d, True, 0.9, f"pass:{d}") for d in DIMENSIONS]
    return SemanticResult("s", dims, True, "mock", "brief.md")


def _sem_fail() -> SemanticResult:
    failed = ["mechanism_explanation", "factual_conflicts"]
    dims = (
        [DimensionResult(d, False, 0.2, f"fail:{d}", []) for d in failed]
        + [DimensionResult(d, True, 0.9, f"pass:{d}") for d in DIMENSIONS if d not in failed]
    )
    return SemanticResult("s", dims, False, "mock", "brief.md")


def _v1() -> str:
    return (SAMPLES / "demo_v1_report.md").read_text(encoding="utf-8")


def _v2() -> str:
    return (SAMPLES / "demo_v2_report.md").read_text(encoding="utf-8")


def _orchestrator(tmp_path: Path) -> TaskOrchestrator:
    return TaskOrchestrator(
        store=_store(tmp_path),
        det_config=AcceptanceConfig(),
        boundary=load_boundary(mode=BoundaryMode.STUB),
    )


# ---------------------------------------------------------------------------
# Happy path
# ---------------------------------------------------------------------------

def test_full_flow_reaches_awaiting_approval(tmp_path):
    orch = _orchestrator(tmp_path)
    result = orch.run(_task(), _v1(), _v2(), "0xRecipient",
                      v1_sem=_sem_fail(), v2_sem=_sem_pass())
    assert result.final_state == AWAITING_HUMAN_APPROVAL


def test_v1_fails_in_flow(tmp_path):
    orch = _orchestrator(tmp_path)
    result = orch.run(_task(), _v1(), _v2(), "0xRecipient",
                      v1_sem=_sem_fail(), v2_sem=_sem_pass())
    assert result.v1_report is not None
    assert not result.v1_report.overall_passed


def test_v2_passes_in_flow(tmp_path):
    orch = _orchestrator(tmp_path)
    result = orch.run(_task(), _v1(), _v2(), "0xRecipient",
                      v1_sem=_sem_fail(), v2_sem=_sem_pass())
    assert result.v2_report is not None
    assert result.v2_report.overall_passed


def test_diff_summary_present(tmp_path):
    orch = _orchestrator(tmp_path)
    result = orch.run(_task(), _v1(), _v2(), "0xRecipient",
                      v1_sem=_sem_fail(), v2_sem=_sem_pass())
    assert result.diff_summary is not None
    assert result.diff_summary["word_count_delta"] > 0


def test_audit_events_cover_key_steps(tmp_path):
    store = _store(tmp_path)
    orch = TaskOrchestrator(store=store, boundary=load_boundary(mode=BoundaryMode.STUB))
    orch.run(_task(), _v1(), _v2(), "0xRecipient",
             v1_sem=_sem_fail(), v2_sem=_sem_pass())
    events = store.load_audit_events("task-001")
    types = {e.event_type for e in events}
    for expected in ["task_created", "status_open", "submission_v1_saved",
                     "acceptance_v1", "feedback_generated", "acceptance_v2",
                     "awaiting_human_approval"]:
        assert expected in types, f"Missing audit event: {expected}"


# ---------------------------------------------------------------------------
# Step sequence integrity
# ---------------------------------------------------------------------------

def test_steps_include_feedback_generated(tmp_path):
    orch = _orchestrator(tmp_path)
    result = orch.run(_task(), _v1(), _v2(), "0xRecipient",
                      v1_sem=_sem_fail(), v2_sem=_sem_pass())
    step_names = [s.step_name for s in result.steps]
    assert "feedback_generated" in step_names


def test_steps_include_awaiting_human_approval(tmp_path):
    orch = _orchestrator(tmp_path)
    result = orch.run(_task(), _v1(), _v2(), "0xRecipient",
                      v1_sem=_sem_fail(), v2_sem=_sem_pass())
    step_names = [s.step_name for s in result.steps]
    assert "awaiting_human_approval" in step_names


def test_status_never_jumps_to_settled(tmp_path):
    store = _store(tmp_path)
    orch = TaskOrchestrator(store=store, boundary=load_boundary(mode=BoundaryMode.STUB))
    orch.run(_task(), _v1(), _v2(), "0xRecipient",
             v1_sem=_sem_fail(), v2_sem=_sem_pass())
    task = store.load_task("task-001")
    assert task.status != BountyStatus.SETTLED


def test_task_persisted_as_accepted(tmp_path):
    store = _store(tmp_path)
    orch = TaskOrchestrator(store=store, boundary=load_boundary(mode=BoundaryMode.STUB))
    orch.run(_task(), _v1(), _v2(), "0xRecipient",
             v1_sem=_sem_fail(), v2_sem=_sem_pass())
    task = store.load_task("task-001")
    assert task.status == BountyStatus.ACCEPTED


def test_submissions_persisted(tmp_path):
    store = _store(tmp_path)
    orch = TaskOrchestrator(store=store, boundary=load_boundary(mode=BoundaryMode.STUB))
    orch.run(_task(), _v1(), _v2(), "0xRecipient",
             v1_sem=_sem_fail(), v2_sem=_sem_pass())
    subs = store.list_submissions("task-001")
    assert len(subs) == 2
    assert subs[0].version == 1
    assert subs[1].version == 2


# ---------------------------------------------------------------------------
# Guard: v1 unexpectedly passes
# ---------------------------------------------------------------------------

def test_flow_stops_if_v1_passes(tmp_path):
    orch = _orchestrator(tmp_path)
    # Use pass_restaking_report as v1 (it passes deterministic)
    v1_pass = (SAMPLES / "pass_restaking_report.md").read_text(encoding="utf-8")
    result = orch.run(_task(), v1_pass, _v2(), "0xRecipient",
                      v1_sem=_sem_pass(), v2_sem=_sem_pass())
    assert result.final_state == "v1_unexpectedly_passed"


# ---------------------------------------------------------------------------
# Summary
# ---------------------------------------------------------------------------

def test_summary_keys(tmp_path):
    orch = _orchestrator(tmp_path)
    result = orch.run(_task(), _v1(), _v2(), "0xRecipient",
                      v1_sem=_sem_fail(), v2_sem=_sem_pass())
    s = result.summary()
    for k in ["task_id", "final_state", "steps", "v1_passed", "v2_passed"]:
        assert k in s
