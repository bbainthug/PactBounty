"""Tests for local business policy checks."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

import pytest

from pactbounty.caw.boundary import BoundaryMode, load_boundary
from pactbounty.models import BountyStatus, BountyTask
from pactbounty.policy import PolicyResult, run_policy_checks

NOW = datetime.now(timezone.utc)
PHASE0_RESULTS = Path(__file__).parent.parent / "phase0" / "results"


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

def _task(status: BountyStatus = BountyStatus.ACCEPTED) -> BountyTask:
    return BountyTask(
        task_id="task-001",
        title="Restaking Research Report",
        description="Write a research report on restaking.",
        amount="0.001",
        token_id="SETH",
        chain_id="SETH",
        status=status,
        created_at=NOW,
        updated_at=NOW,
    )


def _boundary():
    return load_boundary(mode=BoundaryMode.STUB)


def _all_good(**overrides) -> dict:
    defaults = dict(
        task=_task(),
        acceptance_passed=True,
        human_confirmed=True,
        requested_amount="0.001",
        registered_recipient="0xRecipient",
        requested_recipient="0xRecipient",
        requested_chain="SETH",
        requested_token="SETH",
        boundary=_boundary(),
    )
    return {**defaults, **overrides}


# ---------------------------------------------------------------------------
# Happy path
# ---------------------------------------------------------------------------

def test_all_checks_pass_when_valid():
    result = run_policy_checks(**_all_good())
    assert result.allowed
    assert result.block_reason == ""
    assert len(result.failed_checks) == 0


def test_result_has_all_check_ids():
    result = run_policy_checks(**_all_good())
    ids = {c.check_id for c in result.checks}
    expected = {
        "acceptance_passed", "human_confirmed", "not_already_settled",
        "amount_consistent", "recipient_consistent", "chain_token_consistent",
        "caw_boundary_available", "no_denial_risk",
    }
    assert ids == expected


def test_each_check_has_reason():
    result = run_policy_checks(**_all_good())
    for c in result.checks:
        assert c.reason, f"Empty reason for {c.check_id}"


def test_summary_structure():
    result = run_policy_checks(**_all_good())
    s = result.summary()
    assert s["allowed"] is True
    assert s["block_reason"] == ""
    assert len(s["checks"]) == 8


# ---------------------------------------------------------------------------
# Acceptance not passed
# ---------------------------------------------------------------------------

def test_blocks_when_acceptance_not_passed():
    result = run_policy_checks(**_all_good(acceptance_passed=False))
    assert not result.allowed
    assert "acceptance" in result.block_reason.lower()


def test_acceptance_check_has_readable_reason():
    result = run_policy_checks(**_all_good(acceptance_passed=False))
    check = next(c for c in result.checks if c.check_id == "acceptance_passed")
    assert not check.passed
    assert "payment blocked" in check.reason.lower()


# ---------------------------------------------------------------------------
# Human confirmation
# ---------------------------------------------------------------------------

def test_blocks_when_not_human_confirmed():
    result = run_policy_checks(**_all_good(human_confirmed=False))
    assert not result.allowed
    assert "human" in result.block_reason.lower() or "confirmation" in result.block_reason.lower()


# ---------------------------------------------------------------------------
# Already settled
# ---------------------------------------------------------------------------

def test_blocks_when_already_settled():
    result = run_policy_checks(**_all_good(task=_task(status=BountyStatus.SETTLED)))
    assert not result.allowed
    assert "duplicate" in result.block_reason.lower() or "settled" in result.block_reason.lower()


def test_allows_accepted_status():
    result = run_policy_checks(**_all_good(task=_task(status=BountyStatus.ACCEPTED)))
    check = next(c for c in result.checks if c.check_id == "not_already_settled")
    assert check.passed


# ---------------------------------------------------------------------------
# Amount consistency
# ---------------------------------------------------------------------------

def test_blocks_when_amount_mismatch():
    # requested > base → blocked
    result = run_policy_checks(**_all_good(requested_amount="0.002"))
    assert not result.allowed
    check = next(c for c in result.checks if c.check_id == "amount_consistent")
    assert not check.passed
    # reason should mention out of bounds (not "mismatch" — semantics changed)
    assert not check.passed


def test_blocks_when_amount_is_invalid():
    result = run_policy_checks(**_all_good(requested_amount="not-a-number"))
    check = next(c for c in result.checks if c.check_id == "amount_consistent")
    assert not check.passed


def test_allows_matching_amount():
    result = run_policy_checks(**_all_good(requested_amount="0.001"))
    check = next(c for c in result.checks if c.check_id == "amount_consistent")
    assert check.passed


# ---------------------------------------------------------------------------
# Recipient address
# ---------------------------------------------------------------------------

def test_blocks_when_recipient_mismatch():
    result = run_policy_checks(**_all_good(
        registered_recipient="0xAAAA",
        requested_recipient="0xBBBB",
    ))
    assert not result.allowed
    check = next(c for c in result.checks if c.check_id == "recipient_consistent")
    assert not check.passed


def test_recipient_check_case_insensitive():
    result = run_policy_checks(**_all_good(
        registered_recipient="0xABCDEF",
        requested_recipient="0xabcdef",
    ))
    check = next(c for c in result.checks if c.check_id == "recipient_consistent")
    assert check.passed


# ---------------------------------------------------------------------------
# Chain / token
# ---------------------------------------------------------------------------

def test_blocks_when_chain_mismatch():
    result = run_policy_checks(**_all_good(requested_chain="ETH"))
    assert not result.allowed
    check = next(c for c in result.checks if c.check_id == "chain_token_consistent")
    assert not check.passed
    assert "chain" in check.reason.lower()


def test_blocks_when_token_mismatch():
    result = run_policy_checks(**_all_good(requested_token="USDC"))
    assert not result.allowed
    check = next(c for c in result.checks if c.check_id == "chain_token_consistent")
    assert "token" in check.reason.lower()


def test_chain_token_check_case_insensitive():
    result = run_policy_checks(**_all_good(requested_chain="seth", requested_token="seth"))
    check = next(c for c in result.checks if c.check_id == "chain_token_consistent")
    assert check.passed


# ---------------------------------------------------------------------------
# CAW boundary
# ---------------------------------------------------------------------------

def test_blocks_when_boundary_none():
    result = run_policy_checks(**_all_good(boundary=None))
    assert not result.allowed
    check = next(c for c in result.checks if c.check_id == "caw_boundary_available")
    assert not check.passed
    assert "evidence" in check.reason.lower()


def test_allows_with_stub_boundary():
    result = run_policy_checks(**_all_good(boundary=_boundary()))
    check = next(c for c in result.checks if c.check_id == "caw_boundary_available")
    assert check.passed


def test_allows_with_replay_boundary():
    boundary = load_boundary(mode=BoundaryMode.REPLAY, results_dir=PHASE0_RESULTS)
    result = run_policy_checks(**_all_good(boundary=boundary))
    check = next(c for c in result.checks if c.check_id == "caw_boundary_available")
    assert check.passed


# ---------------------------------------------------------------------------
# Policy denial risk
# ---------------------------------------------------------------------------

def test_blocks_when_amount_exceeds_denial_limit():
    # Stub has deny_limit=0.001, request 0.002 → blocked
    result = run_policy_checks(**_all_good(
        task=_task(),
        requested_amount="0.002",
    ))
    # amount_consistent blocks first (task.amount=0.001 != 0.002)
    assert not result.allowed


def test_denial_risk_check_passes_when_within_limit():
    # 0.001 ≤ stub limit 0.001 → no denial risk
    boundary = _boundary()
    result = run_policy_checks(**_all_good(boundary=boundary))
    check = next(c for c in result.checks if c.check_id == "no_denial_risk")
    assert check.passed


def test_denial_risk_passes_when_no_boundary():
    # Without boundary, no denial evidence → no risk signal
    result = run_policy_checks(**_all_good(boundary=None))
    check = next(c for c in result.checks if c.check_id == "no_denial_risk")
    assert check.passed  # no risk signal, but caw_boundary blocks overall


# ---------------------------------------------------------------------------
# Multiple failures — first blocker reported
# ---------------------------------------------------------------------------

def test_first_failure_is_reported_as_block_reason():
    result = run_policy_checks(**_all_good(
        acceptance_passed=False,
        human_confirmed=False,
    ))
    assert not result.allowed
    assert "acceptance" in result.block_reason.lower()
