"""Tests for pactbounty.store — local file persistence."""

from datetime import datetime, timezone
from pathlib import Path

import pytest

from pactbounty.models import (
    AcceptanceResult,
    AcceptanceVerdict,
    AuditEvent,
    BountyStatus,
    BountyTask,
    PactSummary,
    PolicyCheckSummary,
    SettlementReceipt,
    Submission,
)
from pactbounty.store import (
    DataExistsError,
    InvalidStatusTransitionError,
    TaskNotFoundError,
    TaskStore,
)

NOW = datetime.now(timezone.utc)


def _store(tmp_path: Path) -> TaskStore:
    return TaskStore(data_dir=tmp_path)


def _task(task_id: str = "task-001", status: BountyStatus = BountyStatus.DRAFT) -> BountyTask:
    return BountyTask(
        task_id=task_id,
        title="Fix login bug",
        description="OAuth login fails",
        amount="0.001",
        token_id="SETH",
        chain_id="SETH",
        status=status,
        created_at=NOW,
        updated_at=NOW,
    )


# ---------------------------------------------------------------------------
# Task create / load / list
# ---------------------------------------------------------------------------

def test_create_and_load_task(tmp_path):
    store = _store(tmp_path)
    t = _task()
    store.create_task(t)
    loaded = store.load_task("task-001")
    assert loaded.task_id == "task-001"
    assert loaded.amount == "0.001"
    assert loaded.status == BountyStatus.DRAFT


def test_create_task_fails_if_already_exists(tmp_path):
    store = _store(tmp_path)
    store.create_task(_task())
    with pytest.raises(DataExistsError):
        store.create_task(_task())


def test_load_task_raises_if_not_found(tmp_path):
    store = _store(tmp_path)
    with pytest.raises(TaskNotFoundError):
        store.load_task("nonexistent")


def test_save_task_overwrites(tmp_path):
    store = _store(tmp_path)
    store.create_task(_task())
    updated = _task(status=BountyStatus.OPEN)
    store.save_task(updated)
    loaded = store.load_task("task-001")
    assert loaded.status == BountyStatus.OPEN


def test_list_task_ids_empty(tmp_path):
    store = _store(tmp_path)
    assert store.list_task_ids() == []


def test_list_task_ids_multiple(tmp_path):
    store = _store(tmp_path)
    store.create_task(_task("task-001"))
    store.create_task(_task("task-002"))
    ids = store.list_task_ids()
    assert "task-001" in ids
    assert "task-002" in ids


# ---------------------------------------------------------------------------
# Status transitions
# ---------------------------------------------------------------------------

def test_update_status_valid_transition(tmp_path):
    store = _store(tmp_path)
    store.create_task(_task())
    updated = store.update_status("task-001", BountyStatus.OPEN)
    assert updated.status == BountyStatus.OPEN
    # Reload from disk to verify persistence
    reloaded = store.load_task("task-001")
    assert reloaded.status == BountyStatus.OPEN


def test_update_status_invalid_transition(tmp_path):
    store = _store(tmp_path)
    store.create_task(_task())
    with pytest.raises(InvalidStatusTransitionError, match="draft"):
        store.update_status("task-001", BountyStatus.SETTLED)


def test_update_status_terminal_state_blocked(tmp_path):
    store = _store(tmp_path)
    store.create_task(_task(status=BountyStatus.SETTLED))
    with pytest.raises(InvalidStatusTransitionError):
        store.update_status("task-001", BountyStatus.OPEN)


def test_full_happy_path_transition(tmp_path):
    store = _store(tmp_path)
    store.create_task(_task())
    store.update_status("task-001", BountyStatus.OPEN)
    store.update_status("task-001", BountyStatus.IN_REVIEW)
    store.update_status("task-001", BountyStatus.ACCEPTED)
    store.update_status("task-001", BountyStatus.SETTLED)
    assert store.load_task("task-001").status == BountyStatus.SETTLED


# ---------------------------------------------------------------------------
# Submissions
# ---------------------------------------------------------------------------

def _sub(task_id: str = "task-001", version: int = 1) -> Submission:
    return Submission(
        submission_id=f"sub-{version:03d}",
        task_id=task_id,
        version=version,
        submitter="alice",
        content=f"https://github.com/example/pr/{version}",
        submitted_at=NOW,
    )


def test_save_and_load_submission(tmp_path):
    store = _store(tmp_path)
    store.create_task(_task())
    store.save_submission(_sub())
    loaded = store.load_submission("task-001", "sub-001")
    assert loaded.version == 1
    assert loaded.submitter == "alice"


def test_save_submission_twice_raises(tmp_path):
    store = _store(tmp_path)
    store.create_task(_task())
    store.save_submission(_sub())
    with pytest.raises(DataExistsError):
        store.save_submission(_sub())


def test_list_submissions_sorted_by_version(tmp_path):
    store = _store(tmp_path)
    store.create_task(_task())
    store.save_submission(_sub(version=2))
    store.save_submission(_sub(version=1))
    subs = store.list_submissions("task-001")
    assert [s.version for s in subs] == [1, 2]


def test_list_submissions_empty(tmp_path):
    store = _store(tmp_path)
    store.create_task(_task())
    assert store.list_submissions("task-001") == []


# ---------------------------------------------------------------------------
# Acceptance Result
# ---------------------------------------------------------------------------

def test_save_and_load_acceptance_result(tmp_path):
    store = _store(tmp_path)
    store.create_task(_task())
    result = AcceptanceResult(
        result_id="res-001",
        task_id="task-001",
        submission_id="sub-001",
        verdict=AcceptanceVerdict.ACCEPTED,
        rationale="All criteria met",
        evaluated_at=NOW,
    )
    store.save_acceptance_result(result)
    loaded = store.load_acceptance_result("task-001", "res-001")
    assert loaded.verdict == AcceptanceVerdict.ACCEPTED


def test_save_acceptance_result_twice_raises(tmp_path):
    store = _store(tmp_path)
    store.create_task(_task())
    r = AcceptanceResult(
        result_id="res-001",
        task_id="task-001",
        submission_id="sub-001",
        verdict=AcceptanceVerdict.REJECTED,
        rationale="Missing tests",
        evaluated_at=NOW,
    )
    store.save_acceptance_result(r)
    with pytest.raises(DataExistsError):
        store.save_acceptance_result(r)


# ---------------------------------------------------------------------------
# Pact Summary
# ---------------------------------------------------------------------------

def test_save_and_load_pact_summary(tmp_path):
    store = _store(tmp_path)
    store.create_task(_task())
    ps = PactSummary(
        pact_id="pact-abc",
        task_id="task-001",
        wallet_id="wallet-123",
        amount_limit="0.001",
        chain_id="SETH",
        token_id="SETH",
        pact_status="active",
        created_at=NOW,
    )
    store.save_pact_summary(ps)
    loaded = store.load_pact_summary("task-001")
    assert loaded.pact_id == "pact-abc"


def test_save_pact_summary_twice_raises(tmp_path):
    store = _store(tmp_path)
    store.create_task(_task())
    ps = PactSummary(
        pact_id="pact-abc",
        task_id="task-001",
        wallet_id="wallet-123",
        amount_limit="0.001",
        chain_id="SETH",
        token_id="SETH",
        pact_status="active",
        created_at=NOW,
    )
    store.save_pact_summary(ps)
    with pytest.raises(DataExistsError):
        store.save_pact_summary(ps)


# ---------------------------------------------------------------------------
# Policy Check
# ---------------------------------------------------------------------------

def test_save_and_load_policy_check(tmp_path):
    store = _store(tmp_path)
    store.create_task(_task())
    chk = PolicyCheckSummary(
        check_id="chk-001",
        task_id="task-001",
        pact_id="pact-abc",
        amount_requested="0.0005",
        allowed=True,
        checked_at=NOW,
    )
    store.save_policy_check(chk)
    loaded = store.load_policy_check("task-001", "chk-001")
    assert loaded.allowed is True


# ---------------------------------------------------------------------------
# Settlement Receipt
# ---------------------------------------------------------------------------

def test_save_and_load_settlement_receipt(tmp_path):
    store = _store(tmp_path)
    store.create_task(_task())
    rcpt = SettlementReceipt(
        receipt_id="rcpt-001",
        task_id="task-001",
        pact_id="pact-abc",
        tx_hash="0xdeadbeef",
        amount="0.001",
        token_id="SETH",
        chain_id="SETH",
        receipt_status="confirmed",
        settled_at=NOW,
    )
    store.save_settlement_receipt(rcpt)
    loaded = store.load_settlement_receipt("task-001")
    assert loaded.tx_hash == "0xdeadbeef"
    assert loaded.amount == "0.001"


def test_save_settlement_receipt_twice_raises(tmp_path):
    store = _store(tmp_path)
    store.create_task(_task())
    rcpt = SettlementReceipt(
        receipt_id="rcpt-001",
        task_id="task-001",
        pact_id="pact-abc",
        amount="0.001",
        token_id="SETH",
        chain_id="SETH",
        receipt_status="confirmed",
        settled_at=NOW,
    )
    store.save_settlement_receipt(rcpt)
    with pytest.raises(DataExistsError):
        store.save_settlement_receipt(rcpt)


# ---------------------------------------------------------------------------
# Audit Events
# ---------------------------------------------------------------------------

def _event(task_id: str = "task-001", event_type: str = "status_changed", n: int = 1) -> AuditEvent:
    return AuditEvent(
        event_id=f"evt-{n:03d}",
        task_id=task_id,
        event_type=event_type,
        actor="system",
        detail={"seq": n},
        occurred_at=NOW,
    )


def test_append_and_load_audit_events(tmp_path):
    store = _store(tmp_path)
    store.create_task(_task())
    store.append_audit_event(_event(n=1))
    store.append_audit_event(_event(n=2))
    store.append_audit_event(_event(n=3))
    events = store.load_audit_events("task-001")
    assert len(events) == 3
    assert [e.detail["seq"] for e in events] == [1, 2, 3]


def test_audit_events_empty_before_any_append(tmp_path):
    store = _store(tmp_path)
    store.create_task(_task())
    assert store.load_audit_events("task-001") == []


def test_audit_events_append_preserves_existing(tmp_path):
    store = _store(tmp_path)
    store.create_task(_task())
    store.append_audit_event(_event(n=1))
    # Second append must NOT overwrite the first
    store.append_audit_event(_event(n=2))
    events = store.load_audit_events("task-001")
    assert len(events) == 2


def test_audit_events_persistence_across_store_instances(tmp_path):
    store1 = TaskStore(data_dir=tmp_path)
    store1.create_task(_task())
    store1.append_audit_event(_event(n=1))

    store2 = TaskStore(data_dir=tmp_path)
    events = store2.load_audit_events("task-001")
    assert len(events) == 1
    assert events[0].event_id == "evt-001"


# ---------------------------------------------------------------------------
# Data directory isolation (pytest tmp_path — not in repo data/)
# ---------------------------------------------------------------------------

def test_store_data_is_in_tmp_path_not_repo(tmp_path):
    """Verify test data stays in tmp_path, never in the repo data/ dir."""
    store = _store(tmp_path)
    store.create_task(_task())
    task_path = tmp_path / "tasks" / "task-001" / "task.json"
    assert task_path.exists()
    # Must NOT be inside the repo
    repo_data = Path(__file__).parent.parent / "data"
    assert not task_path.is_relative_to(repo_data)
