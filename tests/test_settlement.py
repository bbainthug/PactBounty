"""Tests for settlement idempotency and receipt records."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

import pytest

from pactbounty.models import BountyStatus, BountyTask
from pactbounty.settlement import (
    DuplicateSettlementError,
    SettlementBlockedError,
    SettlementIntent,
    SettlementRegistry,
)
from pactbounty.store import TaskStore

NOW = datetime.now(timezone.utc)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

def _task(task_id: str = "task-001") -> BountyTask:
    return BountyTask(
        task_id=task_id,
        title="Test",
        description="Test task",
        amount="0.001",
        token_id="SETH",
        chain_id="SETH",
        status=BountyStatus.ACCEPTED,
        created_at=NOW,
        updated_at=NOW,
    )


def _registry(tmp_path: Path) -> SettlementRegistry:
    store = TaskStore(data_dir=tmp_path)
    return SettlementRegistry(store=store)


def _create(registry: SettlementRegistry, task_id: str = "task-001") -> SettlementIntent:
    store_path = Path(registry._store.data_dir) / "tasks" / task_id
    store_path.mkdir(parents=True, exist_ok=True)
    # Ensure task file exists so audit events can be saved
    import json
    task_file = store_path / "task.json"
    if not task_file.exists():
        task = _task(task_id)
        task_file.write_text(json.dumps(task.model_dump(mode="json"), default=str))
    return registry.create_intent(
        intent_id=f"intent-{task_id}",
        task_id=task_id,
        request_id=f"req-{task_id}",
        amount="0.001",
        token_id="SETH",
        chain_id="SETH",
        recipient_address="0xRecipient",
        pact_id="pact-abc",
    )


# ---------------------------------------------------------------------------
# Create intent
# ---------------------------------------------------------------------------

def test_create_intent_returns_pending(tmp_path):
    reg = _registry(tmp_path)
    intent = _create(reg)
    assert intent.status == "pending"
    assert intent.request_id == "req-task-001"
    assert intent.amount == "0.001"


def test_create_intent_second_raises(tmp_path):
    reg = _registry(tmp_path)
    _create(reg)
    with pytest.raises(DuplicateSettlementError, match="already exists"):
        _create(reg)


def test_create_intent_different_tasks_ok(tmp_path):
    reg = _registry(tmp_path)
    i1 = _create(reg, "task-001")
    i2 = _create(reg, "task-002")
    assert i1.task_id != i2.task_id


def test_get_intent_returns_correct(tmp_path):
    reg = _registry(tmp_path)
    _create(reg)
    intent = reg.get_intent("task-001")
    assert intent is not None
    assert intent.intent_id == "intent-task-001"


def test_get_intent_none_if_missing(tmp_path):
    reg = _registry(tmp_path)
    assert reg.get_intent("nonexistent") is None


# ---------------------------------------------------------------------------
# Mark confirmed
# ---------------------------------------------------------------------------

def test_mark_confirmed_updates_status(tmp_path):
    reg = _registry(tmp_path)
    _create(reg)
    intent = reg.mark_confirmed("task-001", "cobo-tx-001", "0xhash001",
                                "https://sepolia.etherscan.io/tx/0xhash001")
    assert intent.status == "confirmed"
    assert intent.transaction_hash == "0xhash001"
    assert intent.cobo_transaction_id == "cobo-tx-001"


def test_mark_confirmed_persists_receipt(tmp_path):
    reg = _registry(tmp_path)
    _create(reg)
    reg.mark_confirmed("task-001", "cobo-tx-001", "0xhash001")
    receipt = reg._store.load_settlement_receipt("task-001")
    assert receipt.tx_hash == "0xhash001"
    assert receipt.amount == "0.001"


def test_mark_confirmed_twice_raises(tmp_path):
    reg = _registry(tmp_path)
    _create(reg)
    reg.mark_confirmed("task-001", "cobo-tx-001", "0xhash001")
    with pytest.raises(SettlementBlockedError, match="already confirmed"):
        reg.mark_confirmed("task-001", "cobo-tx-002", "0xhash002")


def test_is_confirmed_true_after_confirm(tmp_path):
    reg = _registry(tmp_path)
    _create(reg)
    assert not reg.is_confirmed("task-001")
    reg.mark_confirmed("task-001", "cobo-tx-001", "0xhash001")
    assert reg.is_confirmed("task-001")


# ---------------------------------------------------------------------------
# Mark failed
# ---------------------------------------------------------------------------

def test_mark_failed_updates_status(tmp_path):
    reg = _registry(tmp_path)
    _create(reg)
    intent = reg.mark_failed("task-001", "Network timeout")
    assert intent.status == "failed"
    assert intent.failure_reason == "Network timeout"


def test_mark_failed_on_confirmed_raises(tmp_path):
    reg = _registry(tmp_path)
    _create(reg)
    reg.mark_confirmed("task-001", "cobo-tx-001", "0xhash001")
    with pytest.raises(SettlementBlockedError):
        reg.mark_failed("task-001", "oops")


# ---------------------------------------------------------------------------
# Manual review
# ---------------------------------------------------------------------------

def test_mark_manual_review(tmp_path):
    reg = _registry(tmp_path)
    _create(reg)
    intent = reg.mark_manual_review("task-001", "Policy denial risk detected")
    assert intent.status == "manual_review"
    assert "Policy denial" in intent.failure_reason


# ---------------------------------------------------------------------------
# Recover pending
# ---------------------------------------------------------------------------

def test_recover_pending_returns_intent(tmp_path):
    reg = _registry(tmp_path)
    _create(reg)
    intent = reg.recover_pending("task-001")
    assert intent.status == "pending"
    assert intent.request_id == "req-task-001"


def test_recover_pending_on_confirmed_raises(tmp_path):
    reg = _registry(tmp_path)
    _create(reg)
    reg.mark_confirmed("task-001", "cobo-tx-001", "0xhash001")
    with pytest.raises(SettlementBlockedError, match="only 'pending'"):
        reg.recover_pending("task-001")


def test_is_pending_true_before_confirm(tmp_path):
    reg = _registry(tmp_path)
    _create(reg)
    assert reg.is_pending("task-001")


def test_is_pending_false_after_confirm(tmp_path):
    reg = _registry(tmp_path)
    _create(reg)
    reg.mark_confirmed("task-001", "cobo-tx-001", "0xhash001")
    assert not reg.is_pending("task-001")


# ---------------------------------------------------------------------------
# Audit events
# ---------------------------------------------------------------------------

def test_audit_events_written_on_create(tmp_path):
    reg = _registry(tmp_path)
    _create(reg)
    events = reg._store.load_audit_events("task-001")
    types = [e.event_type for e in events]
    assert "settlement_intent_created" in types


def test_audit_events_written_on_confirm(tmp_path):
    reg = _registry(tmp_path)
    _create(reg)
    reg.mark_confirmed("task-001", "cobo-tx-001", "0xhash001")
    events = reg._store.load_audit_events("task-001")
    types = [e.event_type for e in events]
    assert "settlement_confirmed" in types


def test_audit_events_written_on_failure(tmp_path):
    reg = _registry(tmp_path)
    _create(reg)
    reg.mark_failed("task-001", "Timeout")
    events = reg._store.load_audit_events("task-001")
    types = [e.event_type for e in events]
    assert "settlement_failed" in types


# ---------------------------------------------------------------------------
# to_receipt
# ---------------------------------------------------------------------------

def test_to_receipt_fields(tmp_path):
    reg = _registry(tmp_path)
    intent = _create(reg)
    reg.mark_confirmed("task-001", "cobo-tx-001", "0xhash001",
                        "https://sepolia.etherscan.io/tx/0xhash001")
    intent = reg.get_intent("task-001")
    receipt = intent.to_receipt()
    assert receipt.tx_hash == "0xhash001"
    assert receipt.amount == "0.001"
    assert receipt.token_id == "SETH"
    assert receipt.chain_id == "SETH"
    assert receipt.receipt_status == "confirmed"
