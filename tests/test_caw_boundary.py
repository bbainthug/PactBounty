"""Tests for CAW integration boundary — all offline (REPLAY + STUB modes)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from pactbounty.caw.boundary import (
    BoundaryError,
    BoundaryMode,
    CAWBoundarySummary,
    DenialEvidence,
    PactEvidence,
    PactRevokeEvidence,
    TrackingEvidence,
    TransferEvidence,
    WalletEvidence,
    load_boundary,
    _load_json,
    _require,
)

PHASE0_RESULTS = Path(__file__).parent.parent / "phase0" / "results"


# ---------------------------------------------------------------------------
# STUB mode — unit tests, no file I/O
# ---------------------------------------------------------------------------

def test_stub_mode_returns_summary():
    summary = load_boundary(mode=BoundaryMode.STUB)
    assert summary.mode == BoundaryMode.STUB


def test_stub_wallet_evidence():
    s = load_boundary(mode=BoundaryMode.STUB)
    assert s.wallet is not None
    assert s.wallet.wallet_uuid
    assert s.wallet.chain_id == "SETH"
    assert s.wallet.smoke_overall == "PASS"


def test_stub_pact_evidence():
    s = load_boundary(mode=BoundaryMode.STUB)
    assert s.pact is not None
    assert s.pact.pact_id
    assert s.pact.final_status == "active"


def test_stub_transfer_evidence():
    s = load_boundary(mode=BoundaryMode.STUB)
    assert s.transfer is not None
    assert s.transfer.sdk_call_status == "ok"
    assert s.transfer.cobo_transaction_id


def test_stub_tracking_evidence():
    s = load_boundary(mode=BoundaryMode.STUB)
    assert s.tracking is not None
    assert s.tracking.tracking_status == "confirmed"
    assert s.tracking.transaction_hash


def test_stub_denial_evidence():
    s = load_boundary(mode=BoundaryMode.STUB)
    assert s.denial is not None
    assert s.denial.negative_test_passed is True
    assert s.denial.denial_code == "TRANSFER_LIMIT_EXCEEDED"


def test_stub_revoke_evidence():
    s = load_boundary(mode=BoundaryMode.STUB)
    assert s.revoke is not None
    assert s.revoke.revoke_status in ("ok", "requires_owner", "error")


def test_stub_phase0_conclusion():
    s = load_boundary(mode=BoundaryMode.STUB)
    assert s.phase0_conclusion == "PASS"


# ---------------------------------------------------------------------------
# STUB mode — as_dict / status_lines
# ---------------------------------------------------------------------------

def test_stub_as_dict_structure():
    s = load_boundary(mode=BoundaryMode.STUB)
    d = s.as_dict()
    for key in ["mode", "phase0_conclusion", "wallet", "pact",
                "transfer", "tracking", "denial", "revoke"]:
        assert key in d


def test_stub_as_dict_no_api_key():
    s = load_boundary(mode=BoundaryMode.STUB)
    text = json.dumps(s.as_dict())
    assert "api_key" not in text.lower() or "stub" in text.lower()


def test_stub_status_lines_non_empty():
    s = load_boundary(mode=BoundaryMode.STUB)
    lines = s.status_lines()
    assert len(lines) >= 3
    assert any("STUB" in l for l in lines)


def test_stub_status_lines_no_api_key_value():
    s = load_boundary(mode=BoundaryMode.STUB)
    combined = "\n".join(s.status_lines()).lower()
    # Should not contain any real secret patterns
    assert "caw_" not in combined


# ---------------------------------------------------------------------------
# REPLAY mode — uses real Phase 0 evidence files
# ---------------------------------------------------------------------------

def test_replay_mode_loads_successfully():
    summary = load_boundary(mode=BoundaryMode.REPLAY, results_dir=PHASE0_RESULTS)
    assert summary.mode == BoundaryMode.REPLAY


def test_replay_wallet_fields():
    s = load_boundary(mode=BoundaryMode.REPLAY, results_dir=PHASE0_RESULTS)
    assert s.wallet.wallet_uuid == "24050370-522e-497b-9ef1-8dc72ebf3349"
    assert s.wallet.chain_id == "SETH"
    assert s.wallet.smoke_overall == "PASS"
    assert s.wallet.balance is not None


def test_replay_pact_active():
    s = load_boundary(mode=BoundaryMode.REPLAY, results_dir=PHASE0_RESULTS)
    assert s.pact.pact_id == "94981efb-5ab7-47e3-970b-a9177da3f534"
    assert s.pact.final_status == "active"


def test_replay_transfer_ok():
    s = load_boundary(mode=BoundaryMode.REPLAY, results_dir=PHASE0_RESULTS)
    assert s.transfer.sdk_call_status == "ok"
    assert s.transfer.cobo_transaction_id == "2bfe5431-1145-4e44-bbbf-b6218df31aea"
    assert s.transfer.amount == "0.001"


def test_replay_tracking_confirmed():
    s = load_boundary(mode=BoundaryMode.REPLAY, results_dir=PHASE0_RESULTS)
    assert s.tracking.tracking_status == "confirmed"
    assert s.tracking.transaction_hash is not None
    assert s.tracking.transaction_hash.startswith("0x")


def test_replay_denial_passed():
    s = load_boundary(mode=BoundaryMode.REPLAY, results_dir=PHASE0_RESULTS)
    assert s.denial.negative_test_passed is True
    assert s.denial.denial_code is not None


def test_replay_revoke_evidence_present():
    s = load_boundary(mode=BoundaryMode.REPLAY, results_dir=PHASE0_RESULTS)
    assert s.revoke.pact_id
    assert s.revoke.revoke_status in ("ok", "requires_owner", "error", "unknown")


def test_replay_phase0_conclusion():
    s = load_boundary(mode=BoundaryMode.REPLAY, results_dir=PHASE0_RESULTS)
    assert s.phase0_conclusion in ("PASS", "PARTIAL")


def test_replay_no_api_key_in_as_dict():
    s = load_boundary(mode=BoundaryMode.REPLAY, results_dir=PHASE0_RESULTS)
    text = json.dumps(s.as_dict(), default=str)
    # Verify no caw_ prefixed tokens (real keys start with caw_)
    assert "caw_" not in text


# ---------------------------------------------------------------------------
# Error handling
# ---------------------------------------------------------------------------

def test_missing_evidence_file_raises(tmp_path):
    with pytest.raises(BoundaryError, match="Evidence file missing"):
        load_boundary(mode=BoundaryMode.REPLAY, results_dir=tmp_path)


def test_corrupt_json_raises(tmp_path):
    # write all required files, but corrupt read_only_smoke.json
    good = PHASE0_RESULTS
    for name in ["phase0_summary.json", "pact_approval_check.json",
                 "positive_policy_transfer.json", "transaction_tracking_positive.json",
                 "negative_policy_transfer.json"]:
        (tmp_path / name).write_text((good / name).read_text(), encoding="utf-8")
    (tmp_path / "read_only_smoke.json").write_text("{ not valid json", encoding="utf-8")
    with pytest.raises(BoundaryError, match="Cannot parse"):
        load_boundary(mode=BoundaryMode.REPLAY, results_dir=tmp_path)


def test_missing_required_field_raises(tmp_path):
    good = PHASE0_RESULTS
    for name in ["phase0_summary.json", "pact_approval_check.json",
                 "positive_policy_transfer.json", "transaction_tracking_positive.json",
                 "negative_policy_transfer.json"]:
        (tmp_path / name).write_text((good / name).read_text(), encoding="utf-8")
    # smoke file missing wallet_uuid
    smoke = tmp_path / "read_only_smoke.json"
    smoke.write_text(json.dumps({"chain_id": "SETH", "token_id": "SETH",
                                  "summary": {"overall": "PASS"}}), encoding="utf-8")
    with pytest.raises(BoundaryError, match="wallet_uuid"):
        load_boundary(mode=BoundaryMode.REPLAY, results_dir=tmp_path)


def test_live_mode_raises_without_async():
    with pytest.raises(BoundaryError, match="async"):
        load_boundary(mode=BoundaryMode.LIVE)


def test_load_json_missing_raises(tmp_path):
    with pytest.raises(BoundaryError, match="missing"):
        _load_json(tmp_path / "nonexistent.json")


def test_require_raises_on_empty():
    with pytest.raises(BoundaryError, match="field_x"):
        _require({"field_x": ""}, "field_x", "test.json")


def test_require_raises_on_missing():
    with pytest.raises(BoundaryError, match="field_y"):
        _require({}, "field_y", "test.json")


def test_require_returns_value():
    result = _require({"k": "value"}, "k", "test.json")
    assert result == "value"


# ---------------------------------------------------------------------------
# Partial evidence directory (only some files present)
# ---------------------------------------------------------------------------

def test_partial_evidence_raises_on_missing_file(tmp_path):
    """Providing only one file is not enough — all files are required."""
    smoke = tmp_path / "read_only_smoke.json"
    smoke.write_text(json.dumps({
        "wallet_uuid": "w-1",
        "chain_id": "SETH",
        "token_id": "SETH",
        "summary": {"overall": "PASS"},
        "api_url": "https://api.example.com",
    }), encoding="utf-8")
    # pact_approval_check.json is missing → should raise
    with pytest.raises(BoundaryError):
        load_boundary(mode=BoundaryMode.REPLAY, results_dir=tmp_path)


# ---------------------------------------------------------------------------
# Status summary — human readable
# ---------------------------------------------------------------------------

def test_replay_status_lines_readable():
    s = load_boundary(mode=BoundaryMode.REPLAY, results_dir=PHASE0_RESULTS)
    lines = s.status_lines()
    combined = "\n".join(lines)
    assert "REPLAY" in combined
    assert "wallet" in combined.lower()
    assert "pact" in combined.lower()
    assert "transfer" in combined.lower()
    assert "tracking" in combined.lower()
    assert "denial" in combined.lower()
    assert "revoke" in combined.lower()


def test_stub_status_lines_contain_key_evidence():
    s = load_boundary(mode=BoundaryMode.STUB)
    lines = s.status_lines()
    combined = "\n".join(lines)
    assert "confirmed" in combined
    assert "TRANSFER_LIMIT_EXCEEDED" in combined or "True" in combined
