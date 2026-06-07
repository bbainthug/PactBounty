"""Tests for pactbounty.models — data contracts and validation rules."""

from datetime import datetime, timezone

import pytest
from pydantic import ValidationError

from pactbounty.models import (
    ALLOWED_TRANSITIONS,
    AcceptanceCriteria,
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

NOW = datetime.now(timezone.utc)


# ---------------------------------------------------------------------------
# BountyTask
# ---------------------------------------------------------------------------

def _task(**kwargs) -> BountyTask:
    defaults = dict(
        task_id="task-001",
        title="Fix login bug",
        description="Login fails for OAuth users",
        amount="0.001",
        token_id="SETH",
        chain_id="SETH",
        status=BountyStatus.DRAFT,
        criteria=[],
        created_at=NOW,
        updated_at=NOW,
    )
    return BountyTask(**(defaults | kwargs))


def test_bounty_task_creates_successfully():
    t = _task()
    assert t.task_id == "task-001"
    assert t.amount == "0.001"
    assert t.status == BountyStatus.DRAFT


def test_bounty_task_amount_decimal_string_preserved():
    t = _task(amount="1.0000")
    assert "." in t.amount


def test_bounty_task_rejects_float_amount():
    with pytest.raises(ValidationError, match="decimal string"):
        _task(amount=0.001)


def test_bounty_task_rejects_negative_amount():
    with pytest.raises(ValidationError, match="non-negative"):
        _task(amount="-1")


def test_bounty_task_rejects_invalid_amount():
    with pytest.raises(ValidationError):
        _task(amount="not-a-number")


def test_bounty_task_rejects_empty_task_id():
    with pytest.raises(ValidationError, match="must not be empty"):
        _task(task_id="  ")


def test_bounty_task_rejects_empty_title():
    with pytest.raises(ValidationError, match="must not be empty"):
        _task(title="")


def test_bounty_task_rejects_invalid_status():
    with pytest.raises(ValidationError):
        _task(status="unknown_status")


def test_bounty_task_with_criteria():
    t = _task(criteria=[AcceptanceCriteria(criterion_id="c1", description="Must pass CI")])
    assert len(t.criteria) == 1


# ---------------------------------------------------------------------------
# Submission
# ---------------------------------------------------------------------------

def test_submission_creates():
    s = Submission(
        submission_id="sub-001",
        task_id="task-001",
        version=1,
        submitter="alice",
        content="https://github.com/example/pr/1",
        submitted_at=NOW,
    )
    assert s.version == 1


def test_submission_rejects_version_zero():
    with pytest.raises(ValidationError, match="version must be >= 1"):
        Submission(
            submission_id="sub-001",
            task_id="task-001",
            version=0,
            submitter="alice",
            content="...",
            submitted_at=NOW,
        )


def test_submission_version_increments():
    s2 = Submission(
        submission_id="sub-002",
        task_id="task-001",
        version=2,
        submitter="alice",
        content="https://github.com/example/pr/2",
        submitted_at=NOW,
    )
    assert s2.version == 2


# ---------------------------------------------------------------------------
# AcceptanceResult
# ---------------------------------------------------------------------------

def test_acceptance_result_creates():
    r = AcceptanceResult(
        result_id="res-001",
        task_id="task-001",
        submission_id="sub-001",
        verdict=AcceptanceVerdict.ACCEPTED,
        rationale="All criteria met",
        evaluated_at=NOW,
    )
    assert r.verdict == AcceptanceVerdict.ACCEPTED


# ---------------------------------------------------------------------------
# PactSummary
# ---------------------------------------------------------------------------

def test_pact_summary_creates():
    p = PactSummary(
        pact_id="pact-abc",
        task_id="task-001",
        wallet_id="wallet-123",
        amount_limit="0.001",
        chain_id="SETH",
        token_id="SETH",
        pact_status="active",
        created_at=NOW,
    )
    assert p.amount_limit == "0.001"


def test_pact_summary_rejects_float_amount_limit():
    with pytest.raises(ValidationError, match="decimal string"):
        PactSummary(
            pact_id="pact-abc",
            task_id="task-001",
            wallet_id="wallet-123",
            amount_limit=0.001,
            chain_id="SETH",
            token_id="SETH",
            pact_status="active",
            created_at=NOW,
        )


# ---------------------------------------------------------------------------
# PolicyCheckSummary
# ---------------------------------------------------------------------------

def test_policy_check_allowed():
    c = PolicyCheckSummary(
        check_id="chk-001",
        task_id="task-001",
        pact_id="pact-abc",
        amount_requested="0.0005",
        allowed=True,
        checked_at=NOW,
    )
    assert c.allowed is True
    assert c.denial_code is None


def test_policy_check_denied():
    c = PolicyCheckSummary(
        check_id="chk-002",
        task_id="task-001",
        pact_id="pact-abc",
        amount_requested="0.002",
        allowed=False,
        denial_code="TRANSFER_LIMIT_EXCEEDED",
        checked_at=NOW,
    )
    assert c.allowed is False
    assert c.denial_code == "TRANSFER_LIMIT_EXCEEDED"


# ---------------------------------------------------------------------------
# SettlementReceipt
# ---------------------------------------------------------------------------

def test_settlement_receipt_creates():
    r = SettlementReceipt(
        receipt_id="rcpt-001",
        task_id="task-001",
        pact_id="pact-abc",
        tx_hash="0xabc123",
        amount="0.001",
        token_id="SETH",
        chain_id="SETH",
        receipt_status="confirmed",
        settled_at=NOW,
    )
    assert r.tx_hash == "0xabc123"


def test_settlement_receipt_rejects_float_amount():
    with pytest.raises(ValidationError, match="decimal string"):
        SettlementReceipt(
            receipt_id="rcpt-001",
            task_id="task-001",
            pact_id="pact-abc",
            amount=0.001,
            token_id="SETH",
            chain_id="SETH",
            receipt_status="confirmed",
            settled_at=NOW,
        )


# ---------------------------------------------------------------------------
# AuditEvent
# ---------------------------------------------------------------------------

def test_audit_event_creates():
    e = AuditEvent(
        event_id="evt-001",
        task_id="task-001",
        event_type="status_changed",
        actor="system",
        detail={"from": "draft", "to": "open"},
        occurred_at=NOW,
    )
    assert e.detail["to"] == "open"


def test_audit_event_empty_detail_defaults():
    e = AuditEvent(
        event_id="evt-002",
        task_id="task-001",
        event_type="created",
        actor="alice",
        occurred_at=NOW,
    )
    assert e.detail == {}


# ---------------------------------------------------------------------------
# BountyStatus transitions
# ---------------------------------------------------------------------------

def test_all_statuses_have_transition_entry():
    for status in BountyStatus:
        assert status in ALLOWED_TRANSITIONS


def test_terminal_statuses_have_no_transitions():
    assert ALLOWED_TRANSITIONS[BountyStatus.SETTLED] == set()
    assert ALLOWED_TRANSITIONS[BountyStatus.CANCELLED] == set()


def test_draft_can_transition_to_open():
    assert BountyStatus.OPEN in ALLOWED_TRANSITIONS[BountyStatus.DRAFT]


def test_draft_cannot_transition_to_settled():
    assert BountyStatus.SETTLED not in ALLOWED_TRANSITIONS[BountyStatus.DRAFT]
