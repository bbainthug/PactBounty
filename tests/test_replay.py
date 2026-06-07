"""Tests for fund-side replay verification."""

from __future__ import annotations

from pathlib import Path

import pytest

from pactbounty.caw.boundary import BoundaryMode, load_boundary
from pactbounty.replay import ReplayReport, run_replay
from pactbounty.settlement import SettlementIntent

PHASE0_RESULTS = Path(__file__).parent.parent / "phase0" / "results"


# ---------------------------------------------------------------------------
# STUB mode — no file I/O
# ---------------------------------------------------------------------------

def test_stub_replay_runs():
    report = run_replay(mode=BoundaryMode.STUB)
    assert report is not None


def test_stub_replay_overall_consistent():
    report = run_replay(mode=BoundaryMode.STUB)
    assert report.overall_consistent


def test_stub_replay_authorization_mode_caw_pact():
    report = run_replay(mode=BoundaryMode.STUB)
    assert report.authorization_mode == "CAW_PACT"


def test_stub_replay_has_all_checks():
    report = run_replay(mode=BoundaryMode.STUB)
    ids = {c.check_id for c in report.checks}
    expected = {
        "wallet_smoke", "pact_active", "transfer_ok",
        "tracking_confirmed", "denial_recorded", "revoke_recorded",
        "local_consistency",
    }
    assert ids == expected


def test_stub_replay_each_check_has_reason():
    report = run_replay(mode=BoundaryMode.STUB)
    for c in report.checks:
        assert c.reason, f"Empty reason for {c.check_id}"


def test_stub_replay_each_check_has_evidence_source():
    report = run_replay(mode=BoundaryMode.STUB)
    for c in report.checks:
        assert c.evidence_source, f"No evidence_source for {c.check_id}"


# ---------------------------------------------------------------------------
# REPLAY mode — real Phase 0 evidence
# ---------------------------------------------------------------------------

def test_replay_mode_runs():
    report = run_replay(mode=BoundaryMode.REPLAY, results_dir=PHASE0_RESULTS)
    assert report is not None


def test_replay_wallet_smoke_pass():
    report = run_replay(mode=BoundaryMode.REPLAY, results_dir=PHASE0_RESULTS)
    check = next(c for c in report.checks if c.check_id == "wallet_smoke")
    assert check.passed
    assert "PASS" in check.reason


def test_replay_pact_active():
    report = run_replay(mode=BoundaryMode.REPLAY, results_dir=PHASE0_RESULTS)
    check = next(c for c in report.checks if c.check_id == "pact_active")
    assert check.passed
    assert "active" in check.reason


def test_replay_transfer_ok():
    report = run_replay(mode=BoundaryMode.REPLAY, results_dir=PHASE0_RESULTS)
    check = next(c for c in report.checks if c.check_id == "transfer_ok")
    assert check.passed
    assert "ok" in check.reason


def test_replay_tracking_confirmed():
    report = run_replay(mode=BoundaryMode.REPLAY, results_dir=PHASE0_RESULTS)
    check = next(c for c in report.checks if c.check_id == "tracking_confirmed")
    assert check.passed
    assert "confirmed" in check.reason
    assert "0x" in check.reason  # tx hash present


def test_replay_denial_recorded():
    report = run_replay(mode=BoundaryMode.REPLAY, results_dir=PHASE0_RESULTS)
    check = next(c for c in report.checks if c.check_id == "denial_recorded")
    assert check.passed
    assert "TRANSFER_LIMIT_EXCEEDED" in check.reason or "True" in check.reason


def test_replay_revoke_recorded():
    report = run_replay(mode=BoundaryMode.REPLAY, results_dir=PHASE0_RESULTS)
    check = next(c for c in report.checks if c.check_id == "revoke_recorded")
    assert check.passed


def test_replay_authorization_mode_caw_pact():
    report = run_replay(mode=BoundaryMode.REPLAY, results_dir=PHASE0_RESULTS)
    assert report.authorization_mode == "CAW_PACT"


def test_replay_overall_consistent():
    report = run_replay(mode=BoundaryMode.REPLAY, results_dir=PHASE0_RESULTS)
    assert report.overall_consistent


# ---------------------------------------------------------------------------
# Local consistency check with settlement intent
# ---------------------------------------------------------------------------

def test_replay_with_consistent_intent():
    intent = SettlementIntent(
        intent_id="i-001",
        task_id="task-001",
        request_id="pactbounty-phase0-positive-001",
        amount="0.001",
        token_id="SETH",
        chain_id="SETH",
        recipient_address="0xRecipient",
        pact_id="94981efb-5ab7-47e3-970b-a9177da3f534",
        status="confirmed",
    )
    report = run_replay(
        mode=BoundaryMode.REPLAY,
        results_dir=PHASE0_RESULTS,
        intent=intent,
    )
    check = next(c for c in report.checks if c.check_id == "local_consistency")
    assert check.passed
    assert "Consistent=True" in check.reason


def test_replay_with_inconsistent_intent():
    intent = SettlementIntent(
        intent_id="i-002",
        task_id="task-001",
        request_id="req-001",
        amount="0.999",       # wrong amount
        token_id="USDC",      # wrong token
        chain_id="ETH",       # wrong chain
        recipient_address="0xRecipient",
        pact_id="pact-abc",
        status="pending",
    )
    report = run_replay(
        mode=BoundaryMode.REPLAY,
        results_dir=PHASE0_RESULTS,
        intent=intent,
    )
    check = next(c for c in report.checks if c.check_id == "local_consistency")
    assert not check.passed
    assert "Consistent=False" in check.reason


def test_replay_without_intent_local_consistency_passes():
    report = run_replay(mode=BoundaryMode.REPLAY, results_dir=PHASE0_RESULTS, intent=None)
    check = next(c for c in report.checks if c.check_id == "local_consistency")
    assert check.passed  # no intent = no conflict


# ---------------------------------------------------------------------------
# as_text / summary
# ---------------------------------------------------------------------------

def test_replay_as_text_readable():
    report = run_replay(mode=BoundaryMode.STUB)
    text = report.as_text()
    assert "Fund-Side Replay Report" in text
    assert "CAW_PACT" in text
    assert len(text) > 100


def test_replay_summary_serialisable():
    import json
    report = run_replay(mode=BoundaryMode.STUB)
    json.dumps(report.summary(), default=str)  # must not raise


def test_replay_summary_has_required_keys():
    report = run_replay(mode=BoundaryMode.STUB)
    s = report.summary()
    for k in ["mode", "overall_consistent", "authorization_mode", "checks"]:
        assert k in s


# ---------------------------------------------------------------------------
# Pre-loaded boundary
# ---------------------------------------------------------------------------

def test_replay_with_pre_loaded_boundary():
    boundary = load_boundary(mode=BoundaryMode.STUB)
    report = run_replay(boundary=boundary)
    assert report.overall_consistent
    assert report.mode == "stub"
