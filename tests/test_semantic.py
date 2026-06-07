"""Tests for semantic acceptance — offline unit tests + optional integration tests.

Unit tests use MockLLMClient (no LLM calls, no network).
Integration tests (marked with @pytest.mark.integration) require OPENAI_API_KEY and are
skipped automatically when the key is absent.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from pactbounty.acceptance.semantic import (
    DIMENSIONS,
    PASSING_SCORE,
    DimensionResult,
    LLMUnavailableError,
    SemanticChecker,
    SemanticConfig,
    SemanticResult,
)

SAMPLES = Path(__file__).parent.parent / "samples" / "reports"
BRIEF_PATH = Path(__file__).parent.parent / "reference_docs" / "restaking_brief.md"

_HAS_API_KEY = bool(os.environ.get("OPENAI_API_KEY", "").strip())


# ---------------------------------------------------------------------------
# MockLLMClient helpers
# ---------------------------------------------------------------------------

def _make_response(score: float, reason: str, evidence: list[str] | None = None) -> str:
    return json.dumps({
        "score": score,
        "passed": score >= PASSING_SCORE,
        "reason": reason,
        "evidence": evidence or [],
    })


def _mock_client(score: float = 0.9, reason: str = "Mock: criteria met.", evidence: list[str] | None = None):
    """Return a mock LLMClient that always returns a fixed canned response."""
    m = MagicMock()
    m.chat.return_value = _make_response(score, reason, evidence or ["Mock evidence snippet."])
    return m


def _mock_client_per_dimension(responses: dict[str, dict]):
    """Mock that returns different responses per dimension (matched by call order)."""
    dims = list(DIMENSIONS)
    call_count = [0]

    def _chat(system, user, max_tokens, temperature):
        idx = min(call_count[0], len(dims) - 1)
        dim = dims[idx]
        call_count[0] += 1
        r = responses.get(dim, {"score": 0.9, "passed": True, "reason": "ok", "evidence": []})
        return json.dumps(r)

    m = MagicMock()
    m.chat.side_effect = _chat
    return m


def _checker_with_mock(mock_client, brief_path: Path = BRIEF_PATH) -> SemanticChecker:
    cfg = SemanticConfig(api_key="mock-key", reference_brief_path=brief_path)
    return SemanticChecker(config=cfg, client=mock_client)


# ---------------------------------------------------------------------------
# Config and LLMUnavailable
# ---------------------------------------------------------------------------

def test_config_has_api_key_true():
    cfg = SemanticConfig(api_key="sk-test")
    assert cfg.has_api_key() is True


def test_config_has_api_key_false():
    cfg = SemanticConfig(api_key="")
    assert cfg.has_api_key() is False


def test_checker_raises_when_no_key_and_no_client():
    cfg = SemanticConfig(api_key="")
    with pytest.raises(LLMUnavailableError, match="OPENAI_API_KEY"):
        SemanticChecker(config=cfg)


def test_checker_accepts_injected_mock_without_key():
    cfg = SemanticConfig(api_key="")
    checker = SemanticChecker(config=cfg, client=_mock_client())
    assert checker is not None


# ---------------------------------------------------------------------------
# DimensionResult structure
# ---------------------------------------------------------------------------

def test_dimension_result_fields():
    d = DimensionResult(
        dimension="mechanism_explanation",
        passed=True,
        score=0.85,
        reason="Clear explanation of restaking mechanics.",
        evidence=["restaking allows validators to reuse staked ETH"],
    )
    assert d.passed
    assert 0.0 <= d.score <= 1.0
    assert d.reason
    assert len(d.evidence) <= 3


def test_dimension_result_fails_below_passing_score():
    d = DimensionResult(
        dimension="risk_specificity",
        passed=False,
        score=0.3,
        reason="Only generic risk statements found.",
        evidence=[],
    )
    assert not d.passed


# ---------------------------------------------------------------------------
# SemanticResult structure
# ---------------------------------------------------------------------------

def test_semantic_result_overall_true_when_all_pass():
    dims = [
        DimensionResult(d, True, 0.9, "ok") for d in DIMENSIONS
    ]
    r = SemanticResult("sub-001", dims, overall_passed=True, llm_model="test", reference_brief_used="brief.md")
    assert r.overall_passed
    assert len(r.failed_dimensions) == 0


def test_semantic_result_overall_false_when_any_fail():
    dims = [DimensionResult(d, True, 0.9, "ok") for d in DIMENSIONS]
    dims[2] = DimensionResult(DIMENSIONS[2], False, 0.3, "too generic")
    r = SemanticResult("sub-001", dims, overall_passed=False, llm_model="test", reference_brief_used="brief.md")
    assert not r.overall_passed
    assert len(r.failed_dimensions) == 1


def test_semantic_result_summary_contains_all_dimensions():
    dims = [DimensionResult(d, True, 0.9, "ok") for d in DIMENSIONS]
    r = SemanticResult("sub-001", dims, overall_passed=True, llm_model="test", reference_brief_used="brief.md")
    summary = r.summary()
    detail_dims = {dd["dimension"] for dd in summary["details"]}
    assert detail_dims == set(DIMENSIONS)


def test_semantic_result_summary_has_reason_and_evidence():
    dims = [DimensionResult(d, True, 0.8, f"reason for {d}", [f"evidence for {d}"]) for d in DIMENSIONS]
    r = SemanticResult("sub-001", dims, overall_passed=True, llm_model="test", reference_brief_used="brief.md")
    for detail in r.summary()["details"]:
        assert detail["reason"]
        assert isinstance(detail["evidence"], list)


# ---------------------------------------------------------------------------
# Mock-based unit tests for SemanticChecker
# ---------------------------------------------------------------------------

def test_checker_runs_all_dimensions(tmp_path):
    brief = tmp_path / "brief.md"
    brief.write_text("# Brief\nRestaking reference content.", encoding="utf-8")
    mock = _mock_client(score=0.9)
    checker = SemanticChecker(config=SemanticConfig(api_key="x", reference_brief_path=brief), client=mock)
    result = checker.run("sub-001", "Some submission text about restaking.")
    assert len(result.dimensions) == len(DIMENSIONS)
    assert mock.chat.call_count == len(DIMENSIONS)


def test_checker_overall_pass_when_all_mock_high(tmp_path):
    brief = tmp_path / "brief.md"
    brief.write_text("# Brief\nReference.", encoding="utf-8")
    checker = _checker_with_mock(_mock_client(score=0.9), brief_path=brief)
    result = checker.run("sub-pass", "Good restaking report text.")
    assert result.overall_passed


def test_checker_overall_fail_when_one_mock_low(tmp_path):
    brief = tmp_path / "brief.md"
    brief.write_text("# Brief\nReference.", encoding="utf-8")
    responses = {d: {"score": 0.9, "passed": True, "reason": "ok", "evidence": []} for d in DIMENSIONS}
    responses["risk_specificity"] = {"score": 0.2, "passed": False, "reason": "Too generic", "evidence": []}
    checker = SemanticChecker(
        config=SemanticConfig(api_key="x", reference_brief_path=brief),
        client=_mock_client_per_dimension(responses),
    )
    result = checker.run("sub-fail", "Weak risk section.")
    assert not result.overall_passed
    failed = [d for d in result.dimensions if d.dimension == "risk_specificity"]
    assert failed and not failed[0].passed


def test_checker_dimension_reason_is_non_empty(tmp_path):
    brief = tmp_path / "brief.md"
    brief.write_text("# Brief\nReference.", encoding="utf-8")
    checker = _checker_with_mock(_mock_client(score=0.7, reason="Adequate coverage."), brief_path=brief)
    result = checker.run("sub-001", "Text.")
    for d in result.dimensions:
        assert d.reason, f"Empty reason for dimension {d.dimension}"


def test_checker_evidence_capped_at_three(tmp_path):
    brief = tmp_path / "brief.md"
    brief.write_text("# Brief\nReference.", encoding="utf-8")
    mock = _mock_client(evidence=["e1", "e2", "e3", "e4", "e5"])
    checker = _checker_with_mock(mock, brief_path=brief)
    result = checker.run("sub-001", "Text.")
    for d in result.dimensions:
        assert len(d.evidence) <= 3


def test_checker_handles_malformed_json_gracefully(tmp_path):
    brief = tmp_path / "brief.md"
    brief.write_text("# Brief\nReference.", encoding="utf-8")
    mock = MagicMock()
    mock.chat.return_value = '```json\n{"score": 0.8, "passed": true, "reason": "ok", "evidence": []}\n```'
    checker = _checker_with_mock(mock, brief_path=brief)
    result = checker.run("sub-001", "Text.")
    assert all(d.score > 0 for d in result.dimensions)


def test_checker_raises_when_brief_missing():
    cfg = SemanticConfig(api_key="x", reference_brief_path=Path("/nonexistent/brief.md"))
    checker = SemanticChecker(config=cfg, client=_mock_client())
    with pytest.raises(FileNotFoundError, match="brief.md"):
        checker.run("sub-001", "Text.")


# ---------------------------------------------------------------------------
# Per-dimension semantic coverage with mock
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("dimension,fail_reason", [
    ("mechanism_explanation", "No explanation of AVS or slashing mechanics."),
    ("protocol_comparison", "Only one protocol mentioned without comparison."),
    ("risk_specificity", "Generic risk statements only."),
    ("task_brief_alignment", "Market trajectory section missing."),
    ("reference_material_usage", "No grounding in verifiable facts."),
    ("factual_conflicts", "Claims EigenLayer removes ETH from consensus."),
])
def test_each_dimension_can_fail(dimension, fail_reason, tmp_path):
    brief = tmp_path / "brief.md"
    brief.write_text("# Brief\nReference.", encoding="utf-8")
    responses = {d: {"score": 0.9, "passed": True, "reason": "ok", "evidence": []} for d in DIMENSIONS}
    responses[dimension] = {"score": 0.1, "passed": False, "reason": fail_reason, "evidence": []}
    checker = SemanticChecker(
        config=SemanticConfig(api_key="x", reference_brief_path=brief),
        client=_mock_client_per_dimension(responses),
    )
    result = checker.run("sub-fail", "Weak submission.")
    failed_dims = [d.dimension for d in result.failed_dimensions]
    assert dimension in failed_dims


@pytest.mark.parametrize("dimension", DIMENSIONS)
def test_each_dimension_can_pass(dimension, tmp_path):
    brief = tmp_path / "brief.md"
    brief.write_text("# Brief\nReference.", encoding="utf-8")
    checker = _checker_with_mock(_mock_client(score=0.9), brief_path=brief)
    result = checker.run("sub-pass", "Strong submission.")
    passed_dims = [d.dimension for d in result.passed_dimensions]
    assert dimension in passed_dims


# ---------------------------------------------------------------------------
# Sample fixture tests (mock LLM, testing data structure not LLM verdict)
# ---------------------------------------------------------------------------

def test_pass_sample_readable(tmp_path):
    """Pass sample can be loaded and processed without error."""
    text = (SAMPLES / "semantic_pass_report.md").read_text(encoding="utf-8")
    brief = tmp_path / "brief.md"
    brief.write_text("# Brief\nReference.", encoding="utf-8")
    checker = _checker_with_mock(_mock_client(score=0.9), brief_path=brief)
    result = checker.run("semantic-pass", text)
    assert result.submission_id == "semantic-pass"
    assert len(result.dimensions) == len(DIMENSIONS)


def test_fail_sample_readable(tmp_path):
    """Fail sample can be loaded and processed without error."""
    text = (SAMPLES / "semantic_fail_report.md").read_text(encoding="utf-8")
    brief = tmp_path / "brief.md"
    brief.write_text("# Brief\nReference.", encoding="utf-8")
    checker = _checker_with_mock(_mock_client(score=0.1), brief_path=brief)
    result = checker.run("semantic-fail", text)
    assert not result.overall_passed


def test_reference_brief_is_present():
    assert BRIEF_PATH.exists(), f"Reference brief missing: {BRIEF_PATH}"


def test_reference_brief_contains_key_sections():
    text = BRIEF_PATH.read_text(encoding="utf-8")
    for keyword in ["EigenLayer", "Symbiotic", "Karak", "slashing", "Known Conflicts"]:
        assert keyword in text, f"Reference brief missing keyword: {keyword}"


# ---------------------------------------------------------------------------
# Integration tests — skipped when OPENAI_API_KEY absent
# ---------------------------------------------------------------------------

@pytest.mark.skipif(not _HAS_API_KEY, reason="OPENAI_API_KEY not set")
def test_integration_pass_sample_semantic_pass():
    """Integration: pass sample should be accepted by real LLM."""
    text = (SAMPLES / "semantic_pass_report.md").read_text(encoding="utf-8")
    cfg = SemanticConfig(reference_brief_path=BRIEF_PATH)
    checker = SemanticChecker(config=cfg)
    result = checker.run("semantic-pass-integration", text)
    assert result.overall_passed, (
        "Integration test: pass sample failed. Details: "
        + str([(d.dimension, d.score, d.reason) for d in result.failed_dimensions])
    )


@pytest.mark.skipif(not _HAS_API_KEY, reason="OPENAI_API_KEY not set")
def test_integration_fail_sample_semantic_fail():
    """Integration: fail sample should be rejected by real LLM."""
    text = (SAMPLES / "semantic_fail_report.md").read_text(encoding="utf-8")
    cfg = SemanticConfig(reference_brief_path=BRIEF_PATH)
    checker = SemanticChecker(config=cfg)
    result = checker.run("semantic-fail-integration", text)
    assert not result.overall_passed, (
        "Integration test: fail sample unexpectedly passed."
    )
