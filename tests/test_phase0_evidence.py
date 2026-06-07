"""Tests for Phase 0 evidence — verify result files exist and contain expected proof fields."""

import json
from pathlib import Path

import pytest

RESULTS_DIR = Path(__file__).parent.parent / "phase0" / "results"

EVIDENCE = {
    "read_only_smoke.json": {
        "required_keys": ["summary"],
        "check": lambda d: d["summary"]["overall"] == "PASS",
        "desc": "smoke test overall=PASS",
    },
    "pact_approval_check.json": {
        "required_keys": ["pact_id", "final_status"],
        "check": lambda d: d["final_status"] == "active",
        "desc": "pact final_status=active",
    },
    "positive_policy_transfer.json": {
        "required_keys": ["sdk_call_status", "cobo_transaction_id"],
        "check": lambda d: d["sdk_call_status"] == "ok",
        "desc": "positive transfer sdk_call_status=ok",
    },
    "transaction_tracking_positive.json": {
        "required_keys": ["tracking_status", "transaction_hash"],
        "check": lambda d: d["tracking_status"] == "confirmed" and d["transaction_hash"],
        "desc": "tracking confirmed with tx_hash",
    },
    "negative_policy_transfer.json": {
        "required_keys": ["negative_test_passed", "denial_code"],
        "check": lambda d: d["negative_test_passed"] is True,
        "desc": "negative test passed=True",
    },
    "phase0_summary.json": {
        "required_keys": ["phase0_conclusion"],
        "check": lambda d: d["phase0_conclusion"] in ("PASS", "PARTIAL"),
        "desc": "phase0_conclusion is PASS or PARTIAL",
    },
}


@pytest.mark.parametrize("filename", EVIDENCE.keys())
def test_evidence_file_exists(filename: str):
    assert (RESULTS_DIR / filename).exists(), f"Missing Phase 0 evidence: {filename}"


@pytest.mark.parametrize("filename,spec", EVIDENCE.items())
def test_evidence_file_readable_json(filename: str, spec: dict):
    path = RESULTS_DIR / filename
    if not path.exists():
        pytest.skip(f"{filename} not found — run Phase 0 scripts first")
    data = json.loads(path.read_text(encoding="utf-8"))
    assert isinstance(data, dict)


@pytest.mark.parametrize("filename,spec", EVIDENCE.items())
def test_evidence_required_keys_present(filename: str, spec: dict):
    path = RESULTS_DIR / filename
    if not path.exists():
        pytest.skip(f"{filename} not found — run Phase 0 scripts first")
    data = json.loads(path.read_text(encoding="utf-8"))
    for key in spec["required_keys"]:
        assert key in data, f"{filename} missing key '{key}'"


@pytest.mark.parametrize("filename,spec", EVIDENCE.items())
def test_evidence_proof_condition(filename: str, spec: dict):
    path = RESULTS_DIR / filename
    if not path.exists():
        pytest.skip(f"{filename} not found — run Phase 0 scripts first")
    data = json.loads(path.read_text(encoding="utf-8"))
    assert spec["check"](data), f"{filename}: proof condition failed — {spec['desc']}"


@pytest.mark.parametrize("filename", EVIDENCE.keys())
def test_evidence_no_plaintext_api_key(filename: str):
    path = RESULTS_DIR / filename
    if not path.exists():
        pytest.skip(f"{filename} not found — run Phase 0 scripts first")
    text = path.read_text(encoding="utf-8")
    data = json.loads(text)
    _assert_no_raw_api_key(data, filename)


def _assert_no_raw_api_key(obj, context: str):
    """Recursively verify api_key fields are redacted (<present> or absent)."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k == "api_key" and v:
                assert v == "<present>", (
                    f"{context}: api_key must be '<present>' in saved files, got a raw value"
                )
            else:
                _assert_no_raw_api_key(v, context)
    elif isinstance(obj, list):
        for item in obj:
            _assert_no_raw_api_key(item, context)
