"""Unit tests for live CAW settlement path.

All tests are fully offline — no real CAW calls. The live adapter is mocked
at the settlement_flow import boundary. Tests verify:
- human_confirmed=False blocks before any live call
- policy blocked before live call
- existing pending intent → query-only (execute_live_transfer NOT called)
- existing confirmed intent → duplicate_blocked (no new call)
- policy_denied captured, no auto-retry
- no duplicate submit when intent already persisted
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from pactbounty.acceptance.semantic import DIMENSIONS, DimensionResult, SemanticResult
from pactbounty.acceptance.report import generate_report
from pactbounty.approval import PaymentProposal, generate_payment_proposal
from pactbounty.caw.boundary import BoundaryMode, load_boundary
from pactbounty.caw.live_adapter import LiveTransferResult, LiveCAWPolicyDenied
from pactbounty.models import BountyStatus, BountyTask
from pactbounty.settlement import SettlementRegistry
from pactbounty.settlement_flow import run_settlement_flow
from pactbounty.store import TaskStore

NOW = datetime.now(timezone.utc)
SAMPLES = Path(__file__).parent.parent / "samples" / "reports"


def _task(status: BountyStatus = BountyStatus.ACCEPTED) -> BountyTask:
    return BountyTask(
        task_id="live-test-001",
        title="Restaking Report",
        description="Test",
        amount="0.001",
        token_id="SETH",
        chain_id="SETH",
        status=status,
        created_at=NOW,
        updated_at=NOW,
    )


def _sem_pass():
    dims = [DimensionResult(d, True, 0.9, f"pass:{d}") for d in DIMENSIONS]
    return SemanticResult("v2", dims, True, "mock", "brief.md")


def _store(tmp_path: Path) -> TaskStore:
    store = TaskStore(data_dir=tmp_path)
    task_dir = tmp_path / "tasks" / "live-test-001"
    task_dir.mkdir(parents=True)
    t = _task()
    (task_dir / "task.json").write_text(
        json.dumps(t.model_dump(mode="json"), default=str)
    )
    return store


def _proposal(confirmed: bool = True) -> PaymentProposal:
    text = (SAMPLES / "demo_v2_report.md").read_text(encoding="utf-8")
    report = generate_report("v2", "v2", text, semantic_result=_sem_pass())
    boundary = load_boundary(mode=BoundaryMode.STUB)
    p = generate_payment_proposal(
        task=_task(),
        acceptance_report=report,
        registered_recipient="0xRecipient",
        boundary=boundary,
    )
    p.human_confirmed = confirmed
    # Give it a real-looking pact_id so LIVE path doesn't fail on pact_id validation
    p.pact_id = "94981efb-5ab7-47e3-970b-a9177da3f534"
    return p


def _live_confirmed_result() -> LiveTransferResult:
    return LiveTransferResult(
        idempotency_key="pactbounty-biz-live-test-001",
        pact_id="94981efb-5ab7-47e3-970b-a9177da3f534",
        chain_id="SETH",
        token_id="SETH",
        amount="0.001",
        recipient_address="0xRecipient",
        status="confirmed",
        cobo_transaction_id="cobo-mock-tx-id",
        transaction_hash="0xmock-tx-hash",
        explorer_url="https://sepolia.etherscan.io/tx/0xmock-tx-hash",
        polling_attempts=1,
    )


_EXEC = "pactbounty.caw.live_adapter.execute_live_transfer"
_QUERY = "pactbounty.caw.live_adapter.query_live_transfer_status"


def _live_denied_result() -> LiveTransferResult:
    return LiveTransferResult(
        idempotency_key="pactbounty-biz-live-test-001",
        pact_id="94981efb-5ab7-47e3-970b-a9177da3f534",
        chain_id="SETH",
        token_id="SETH",
        amount="0.001",
        recipient_address="0xRecipient",
        status="policy_denied",
        denial_code="TRANSFER_LIMIT_EXCEEDED",
        denial_reason="Amount exceeds policy limit",
    )


# ---------------------------------------------------------------------------
# 1. human_confirmed=False blocks before any live call
# ---------------------------------------------------------------------------

def test_live_blocks_when_not_confirmed(tmp_path):
    """human_confirmed=False must block before any CAW network call."""
    with patch(_EXEC) as mock_live:
        result = run_settlement_flow(
            proposal=_proposal(confirmed=False),
            store=_store(tmp_path),
            mode=BoundaryMode.LIVE,
            boundary=load_boundary(mode=BoundaryMode.STUB),
            enable_live_caw=True,
            live_api_url="https://example.com",
            live_owner_api_key="test-key",
            live_wallet_id="wallet-id",
        )
    assert result.final_status == "blocked_no_confirmation"
    mock_live.assert_not_called()


# ---------------------------------------------------------------------------
# 2. Policy blocked before live call
# ---------------------------------------------------------------------------

def test_live_blocked_by_policy_before_caw_call(tmp_path):
    """A SETTLED task must be blocked by policy gate, not reach live adapter."""
    settled_task = _task(status=BountyStatus.SETTLED)
    with patch(_EXEC) as mock_live:
        result = run_settlement_flow(
            proposal=_proposal(confirmed=True),
            store=_store(tmp_path),
            task=settled_task,
            mode=BoundaryMode.LIVE,
            boundary=load_boundary(mode=BoundaryMode.STUB),
            enable_live_caw=True,
            live_api_url="https://example.com",
            live_owner_api_key="test-key",
            live_wallet_id="wallet-id",
        )
    assert result.final_status == "blocked_by_policy"
    mock_live.assert_not_called()


# ---------------------------------------------------------------------------
# 3. Existing pending intent → query-only (execute_live_transfer NOT called)
# ---------------------------------------------------------------------------

def test_pending_intent_uses_query_only(tmp_path):
    """When pending intent exists, must call query_live_transfer_status, NOT execute_live_transfer."""
    store = _store(tmp_path)
    # Persist a pending intent directly
    store.save_settlement_intent("live-test-001", {
        "intent_id": "intent-live-live-test-001",
        "task_id": "live-test-001",
        "request_id": "pactbounty-biz-live-test-001",
        "amount": "0.001",
        "token_id": "SETH",
        "chain_id": "SETH",
        "recipient_address": "0xRecipient",
        "pact_id": "94981efb-5ab7-47e3-970b-a9177da3f534",
        "status": "pending",
        "cobo_transaction_id": None,
        "transaction_hash": None,
        "explorer_url": None,
        "failure_reason": None,
        "denial_code": None,
        "denial_reason": None,
        "created_at": NOW.isoformat(),
        "updated_at": NOW.isoformat(),
    })

    with patch(_EXEC) as mock_exec, \
         patch(_QUERY,
               new=AsyncMock(return_value=_live_confirmed_result())) as mock_query:
        result = run_settlement_flow(
            proposal=_proposal(confirmed=True),
            store=store,
            mode=BoundaryMode.LIVE,
            boundary=load_boundary(mode=BoundaryMode.STUB),
            enable_live_caw=True,
            live_api_url="https://example.com",
            live_owner_api_key="test-key",
            live_wallet_id="wallet-id",
        )

    mock_exec.assert_not_called()
    mock_query.assert_called_once()
    assert result.final_status == "confirmed"
    assert result.receipt_summary is not None


# ---------------------------------------------------------------------------
# 4. Existing confirmed intent → duplicate_blocked
# ---------------------------------------------------------------------------

def test_confirmed_intent_is_duplicate_blocked(tmp_path):
    """When confirmed intent exists, must return duplicate_blocked immediately."""
    store = _store(tmp_path)
    store.save_settlement_intent("live-test-001", {
        "intent_id": "intent-live-live-test-001",
        "task_id": "live-test-001",
        "request_id": "pactbounty-biz-live-test-001",
        "amount": "0.001",
        "token_id": "SETH",
        "chain_id": "SETH",
        "recipient_address": "0xRecipient",
        "pact_id": "94981efb-5ab7-47e3-970b-a9177da3f534",
        "status": "confirmed",
        "cobo_transaction_id": "cobo-id",
        "transaction_hash": "0xhash",
        "explorer_url": "https://sepolia.etherscan.io/tx/0xhash",
        "failure_reason": None,
        "denial_code": None,
        "denial_reason": None,
        "created_at": NOW.isoformat(),
        "updated_at": NOW.isoformat(),
    })

    with patch(_EXEC) as mock_exec, \
         patch(_QUERY) as mock_query:
        result = run_settlement_flow(
            proposal=_proposal(confirmed=True),
            store=store,
            mode=BoundaryMode.LIVE,
            boundary=load_boundary(mode=BoundaryMode.STUB),
            enable_live_caw=True,
            live_api_url="https://example.com",
            live_owner_api_key="test-key",
            live_wallet_id="wallet-id",
        )

    mock_exec.assert_not_called()
    mock_query.assert_not_called()
    assert result.final_status == "duplicate_blocked"


# ---------------------------------------------------------------------------
# 5. policy_denied captured, no auto-retry
# ---------------------------------------------------------------------------

def test_policy_denied_no_auto_retry(tmp_path):
    """Policy denial must be captured and must not be retried automatically."""
    store = _store(tmp_path)

    with patch(_EXEC,
               new=AsyncMock(side_effect=LiveCAWPolicyDenied(
                   "TRANSFER_LIMIT_EXCEEDED", "Amount exceeds limit"
               ))):
        result1 = run_settlement_flow(
            proposal=_proposal(confirmed=True),
            store=store,
            mode=BoundaryMode.LIVE,
            boundary=load_boundary(mode=BoundaryMode.STUB),
            enable_live_caw=True,
            live_api_url="https://example.com",
            live_owner_api_key="test-key",
            live_wallet_id="wallet-id",
        )

    assert result1.final_status == "policy_denied"
    assert "TRANSFER_LIMIT_EXCEEDED" in (result1.error or "")

    # Second run must not call execute_live_transfer again
    with patch(_EXEC) as mock_exec2, \
         patch(_QUERY) as mock_query2:
        result2 = run_settlement_flow(
            proposal=_proposal(confirmed=True),
            store=store,
            mode=BoundaryMode.LIVE,
            boundary=load_boundary(mode=BoundaryMode.STUB),
            enable_live_caw=True,
            live_api_url="https://example.com",
            live_owner_api_key="test-key",
            live_wallet_id="wallet-id",
        )

    mock_exec2.assert_not_called()
    mock_query2.assert_not_called()
    assert result2.final_status == "policy_denied"
    assert "No auto-retry" in (result2.error or "")


# ---------------------------------------------------------------------------
# 6. No duplicate submit when intent already persisted
# ---------------------------------------------------------------------------

def test_no_duplicate_submit_on_second_call(tmp_path):
    """Second call with confirmed intent must not call execute_live_transfer again."""
    store = _store(tmp_path)

    with patch(_EXEC,
               new=AsyncMock(return_value=_live_confirmed_result())):
        result1 = run_settlement_flow(
            proposal=_proposal(confirmed=True),
            store=store,
            mode=BoundaryMode.LIVE,
            boundary=load_boundary(mode=BoundaryMode.STUB),
            enable_live_caw=True,
            live_api_url="https://example.com",
            live_owner_api_key="test-key",
            live_wallet_id="wallet-id",
        )
    assert result1.final_status == "confirmed"

    # Second call — must be blocked, no new transfer
    with patch(_EXEC) as mock_exec2, \
         patch(_QUERY) as mock_query2:
        result2 = run_settlement_flow(
            proposal=_proposal(confirmed=True),
            store=store,
            mode=BoundaryMode.LIVE,
            boundary=load_boundary(mode=BoundaryMode.STUB),
            enable_live_caw=True,
            live_api_url="https://example.com",
            live_owner_api_key="test-key",
            live_wallet_id="wallet-id",
        )

    mock_exec2.assert_not_called()
    mock_query2.assert_not_called()
    assert result2.final_status == "duplicate_blocked"


# ---------------------------------------------------------------------------
# 7. Evidence fallback — confirmed evidence file → duplicate_blocked
# ---------------------------------------------------------------------------

def test_evidence_fallback_blocks_new_transfer(tmp_path):
    """If business_flow_caw_settlement.json shows confirmed, reconstructing intent
    from it must result in duplicate_blocked on subsequent run — no new transfer."""
    import json as _json
    from pathlib import Path
    from pactbounty.store import TaskStore

    # Simulate what the evidence fallback does:
    # write a confirmed settlement_intent.json from evidence data
    task_id = "live-test-001"
    data_dir = tmp_path / "smoke_data"
    task_dir = data_dir / "tasks" / task_id
    task_dir.mkdir(parents=True)

    # Write base task.json
    t = _task()
    (task_dir / "task.json").write_text(
        _json.dumps(t.model_dump(mode="json"), default=str)
    )

    # Write the reconstructed confirmed intent (as evidence fallback would)
    store = TaskStore(data_dir=data_dir)
    store.save_settlement_intent(task_id, {
        "intent_id": f"intent-live-{task_id}",
        "task_id": task_id,
        "request_id": "pactbounty-biz-live-test-001",
        "amount": "0.001",
        "token_id": "SETH",
        "chain_id": "SETH",
        "recipient_address": "0xRecipient",
        "pact_id": "94981efb-5ab7-47e3-970b-a9177da3f534",
        "status": "confirmed",
        "cobo_transaction_id": "cobo-evidence-id",
        "transaction_hash": "0xevidence-hash",
        "explorer_url": "https://sepolia.etherscan.io/tx/0xevidence-hash",
        "failure_reason": None,
        "denial_code": None,
        "denial_reason": None,
        "created_at": "2026-06-09T13:52:23+00:00",
        "updated_at": "2026-06-09T13:52:23+00:00",
    })

    # Run settlement — confirmed intent should trigger duplicate_blocked
    with patch(_EXEC) as mock_exec, \
         patch(_QUERY) as mock_query:
        result = run_settlement_flow(
            proposal=_proposal(confirmed=True),
            store=store,
            mode=BoundaryMode.LIVE,
            boundary=load_boundary(mode=BoundaryMode.STUB),
            enable_live_caw=True,
            live_api_url="https://example.com",
            live_owner_api_key="test-key",
            live_wallet_id="wallet-id",
        )

    mock_exec.assert_not_called()
    mock_query.assert_not_called()
    assert result.final_status == "duplicate_blocked"
    assert "duplicate" in (result.error or "").lower() or "confirmed" in (result.error or "").lower()
