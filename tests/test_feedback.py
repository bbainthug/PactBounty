"""Tests for feedback generation — offline unit tests + optional LLM-enhanced path."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from pactbounty.acceptance.deterministic import AcceptanceConfig, run_all_checks
from pactbounty.acceptance.feedback import (
    FeedbackItem,
    FeedbackReport,
    generate_feedback,
    generate_from_deterministic,
    generate_from_semantic,
)
from pactbounty.acceptance.semantic import (
    DIMENSIONS,
    DimensionResult,
    SemanticResult,
)

SAMPLES = Path(__file__).parent.parent / "samples" / "reports"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _det_result(text: str, config: AcceptanceConfig | None = None):
    return run_all_checks("sub-001", text, config or AcceptanceConfig())


def _sem_result(failed_dims: list[str], passed_dims: list[str] | None = None) -> SemanticResult:
    all_passed = passed_dims or [d for d in DIMENSIONS if d not in failed_dims]
    dims = (
        [DimensionResult(d, False, 0.2, f"Failed: {d}", [f"evidence for {d}"]) for d in failed_dims]
        + [DimensionResult(d, True, 0.9, f"Passed: {d}") for d in all_passed]
    )
    overall = len(failed_dims) == 0
    return SemanticResult("sub-001", dims, overall, "test-model", "brief.md")


def _pass_text() -> str:
    return (SAMPLES / "pass_restaking_report.md").read_text(encoding="utf-8")


def _fail_short_text() -> str:
    return (SAMPLES / "fail_too_short.md").read_text(encoding="utf-8")


def _fail_placeholder_text() -> str:
    return (SAMPLES / "fail_has_placeholders.md").read_text(encoding="utf-8")


def _fail_stuffing_text() -> str:
    return (SAMPLES / "fail_duplicate_stuffing.md").read_text(encoding="utf-8")


def _semantic_fail_text() -> str:
    return (SAMPLES / "semantic_fail_report.md").read_text(encoding="utf-8")


# ---------------------------------------------------------------------------
# FeedbackItem and FeedbackReport structure
# ---------------------------------------------------------------------------

def test_feedback_item_fields():
    item = FeedbackItem(
        source="deterministic",
        rule_or_dimension="word_count",
        problem="Too short.",
        suggestion="Add more content.",
        evidence=["Word count 50 is below minimum 800."],
    )
    assert item.source == "deterministic"
    assert item.problem
    assert item.suggestion
    assert len(item.evidence) <= 3


def test_feedback_report_has_feedback_true_when_items():
    report = FeedbackReport(
        submission_id="sub-001",
        overall_passed=False,
        items=[FeedbackItem("deterministic", "word_count", "p", "s")],
    )
    assert report.has_feedback


def test_feedback_report_has_feedback_false_when_empty():
    report = FeedbackReport(submission_id="sub-001", overall_passed=True, items=[])
    assert not report.has_feedback


def test_feedback_report_disclaimer_present():
    report = FeedbackReport(submission_id="sub-001", overall_passed=False, items=[])
    assert "payment" in report.disclaimer.lower() or "judgment" in report.disclaimer.lower()
    assert "final" in report.disclaimer.lower()


def test_feedback_report_summary_structure():
    report = FeedbackReport(
        submission_id="sub-001",
        overall_passed=False,
        items=[FeedbackItem("deterministic", "word_count", "problem", "suggestion", ["e1"])],
    )
    s = report.summary()
    assert s["submission_id"] == "sub-001"
    assert s["overall_passed"] is False
    assert s["feedback_count"] == 1
    assert s["disclaimer"]
    assert len(s["items"]) == 1
    assert s["items"][0]["rule_or_dimension"] == "word_count"
    assert s["items"][0]["problem"]
    assert s["items"][0]["suggestion"]


def test_feedback_report_as_text_pass_message():
    report = FeedbackReport(submission_id="sub-001", overall_passed=True, items=[])
    text = report.as_text()
    assert "passed" in text.lower()
    assert "No revision" in text


def test_feedback_report_as_text_fail_includes_items():
    report = FeedbackReport(
        submission_id="sub-001",
        overall_passed=False,
        items=[FeedbackItem("deterministic", "word_count", "Too short.", "Add more.", ["50 words"])],
    )
    text = report.as_text()
    assert "word_count" in text
    assert "Too short." in text
    assert "Add more." in text
    assert "50 words" in text


def test_feedback_report_as_text_contains_disclaimer():
    report = FeedbackReport(submission_id="sub-001", overall_passed=False, items=[])
    assert "Disclaimer" in report.as_text() or "automated" in report.as_text()


# ---------------------------------------------------------------------------
# generate_from_deterministic
# ---------------------------------------------------------------------------

def test_det_feedback_word_count_fail():
    result = _det_result(_fail_short_text())
    items = generate_from_deterministic(result)
    rule_ids = [i.rule_or_dimension for i in items]
    assert "word_count" in rule_ids


def test_det_feedback_placeholder_fail():
    result = _det_result(_fail_placeholder_text())
    items = generate_from_deterministic(result)
    rule_ids = [i.rule_or_dimension for i in items]
    assert "no_placeholders" in rule_ids


def test_det_feedback_stuffing_fail():
    result = _det_result(_fail_stuffing_text())
    items = generate_from_deterministic(result)
    rule_ids = [i.rule_or_dimension for i in items]
    assert "no_duplicate_stuffing" in rule_ids


def test_det_feedback_pass_sample_no_items():
    result = _det_result(_pass_text())
    items = generate_from_deterministic(result)
    assert items == []


def test_det_feedback_items_have_problem_and_suggestion():
    result = _det_result(_fail_short_text())
    items = generate_from_deterministic(result)
    for item in items:
        assert item.problem, f"Empty problem for {item.rule_or_dimension}"
        assert item.suggestion, f"Empty suggestion for {item.rule_or_dimension}"


def test_det_feedback_items_have_evidence():
    result = _det_result(_fail_short_text())
    items = generate_from_deterministic(result)
    for item in items:
        assert item.evidence, f"No evidence for {item.rule_or_dimension}"


def test_det_feedback_no_payment_language():
    result = _det_result(_fail_short_text())
    items = generate_from_deterministic(result)
    for item in items:
        assert "payment" not in item.suggestion.lower()
        assert "approved" not in item.suggestion.lower()


# ---------------------------------------------------------------------------
# generate_from_semantic
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("dimension", DIMENSIONS)
def test_sem_feedback_each_dimension_can_generate(dimension):
    result = _sem_result(failed_dims=[dimension])
    items = generate_from_semantic(result)
    assert any(i.rule_or_dimension == dimension for i in items)


def test_sem_feedback_factual_conflicts_names_specific_errors():
    result = _sem_result(failed_dims=["factual_conflicts"])
    items = generate_from_semantic(result)
    conflict_item = next(i for i in items if i.rule_or_dimension == "factual_conflicts")
    # Should mention at least one of the known wrong claims
    combined = conflict_item.problem + conflict_item.suggestion
    assert any(kw in combined for kw in ["EigenLayer", "Symbiotic", "Babylon", "consensus", "slashing"])


def test_sem_feedback_mechanism_mentions_avs_or_slashing():
    result = _sem_result(failed_dims=["mechanism_explanation"])
    items = generate_from_semantic(result)
    item = next(i for i in items if i.rule_or_dimension == "mechanism_explanation")
    combined = item.problem + item.suggestion
    assert any(kw in combined for kw in ["AVS", "slashing", "ETH", "consensus"])


def test_sem_feedback_pass_produces_no_items():
    result = _sem_result(failed_dims=[])
    items = generate_from_semantic(result)
    assert items == []


def test_sem_feedback_items_have_problem_and_suggestion():
    result = _sem_result(failed_dims=["protocol_comparison", "risk_specificity"])
    items = generate_from_semantic(result)
    for item in items:
        assert item.problem
        assert item.suggestion


def test_sem_feedback_no_payment_or_final_judgment():
    result = _sem_result(failed_dims=list(DIMENSIONS))
    items = generate_from_semantic(result)
    for item in items:
        combined = (item.problem + item.suggestion).lower()
        assert "payment" not in combined
        assert "final decision" not in combined
        assert "approved" not in combined


# ---------------------------------------------------------------------------
# generate_feedback — combined
# ---------------------------------------------------------------------------

def test_generate_feedback_both_results_combined():
    det = _det_result(_fail_short_text())
    sem = _sem_result(failed_dims=["mechanism_explanation"])
    report = generate_feedback("sub-001", _fail_short_text(), det, sem)
    sources = {i.source for i in report.items}
    assert "deterministic" in sources
    assert "semantic" in sources


def test_generate_feedback_overall_passed_when_both_pass():
    det = _det_result(_pass_text())
    sem = _sem_result(failed_dims=[])
    report = generate_feedback("sub-001", _pass_text(), det, sem)
    assert report.overall_passed
    assert not report.has_feedback


def test_generate_feedback_overall_failed_when_det_fails():
    det = _det_result(_fail_short_text())
    report = generate_feedback("sub-001", _fail_short_text(), det, None)
    assert not report.overall_passed
    assert report.has_feedback


def test_generate_feedback_overall_failed_when_sem_fails():
    sem = _sem_result(failed_dims=["risk_specificity"])
    report = generate_feedback("sub-001", "some text", None, sem)
    assert not report.overall_passed
    assert report.has_feedback


def test_generate_feedback_no_results_is_passed():
    report = generate_feedback("sub-001", "text", None, None)
    assert report.overall_passed
    assert not report.has_feedback


def test_generate_feedback_disclaimer_present():
    det = _det_result(_fail_short_text())
    report = generate_feedback("sub-001", _fail_short_text(), det)
    assert report.disclaimer
    text = report.as_text()
    assert "Disclaimer" in text or "automated" in text.lower()


def test_generate_feedback_not_llm_enhanced_without_client():
    det = _det_result(_fail_short_text())
    report = generate_feedback("sub-001", _fail_short_text(), det)
    assert not report.llm_enhanced


# ---------------------------------------------------------------------------
# Covering all 10 failure modes
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("rule_id,sample", [
    ("word_count",            "fail_too_short.md"),
    ("required_sections",     "fail_missing_sections.md"),
    ("protocol_coverage",     "fail_insufficient_protocols.md"),
    ("no_placeholders",       "fail_has_placeholders.md"),
    ("no_duplicate_stuffing", "fail_duplicate_stuffing.md"),
])
def test_det_failure_mode_covered(rule_id, sample):
    text = (SAMPLES / sample).read_text(encoding="utf-8")
    config = AcceptanceConfig(min_protocol_count=3) if rule_id == "protocol_coverage" else AcceptanceConfig()
    det = _det_result(text, config)
    report = generate_feedback(f"sub-{rule_id}", text, det)
    rule_ids = [i.rule_or_dimension for i in report.items]
    assert rule_id in rule_ids, f"Expected {rule_id} in feedback items, got {rule_ids}"


@pytest.mark.parametrize("dimension", DIMENSIONS)
def test_sem_failure_mode_covered(dimension):
    sem = _sem_result(failed_dims=[dimension])
    report = generate_feedback(f"sub-{dimension}", "text", None, sem)
    dims = [i.rule_or_dimension for i in report.items]
    assert dimension in dims


# ---------------------------------------------------------------------------
# LLM-enhanced path (mock)
# ---------------------------------------------------------------------------

def _mock_llm_client(response_items: list[dict] | None = None):
    items = response_items or [
        {"rule_or_dimension": d, "problem": f"LLM problem for {d}",
         "suggestion": f"LLM suggestion for {d}", "evidence": ["llm evidence"]}
        for d in DIMENSIONS
    ]
    mock = MagicMock()
    mock.chat.return_value = json.dumps(items)
    return mock


def test_llm_enhanced_flag_set():
    det = _det_result(_fail_short_text())
    mock = _mock_llm_client([
        {"rule_or_dimension": "word_count", "problem": "LLM: too short",
         "suggestion": "LLM: write more", "evidence": ["50 words"]}
    ])
    report = generate_feedback("sub-001", _fail_short_text(), det, None, llm_client=mock)
    assert report.llm_enhanced


def test_llm_enhanced_uses_llm_suggestion():
    det = _det_result(_fail_short_text())
    mock = _mock_llm_client([
        {"rule_or_dimension": "word_count", "problem": "LLM: too short",
         "suggestion": "LLM: add substantive content to each section", "evidence": []}
    ])
    report = generate_feedback("sub-001", _fail_short_text(), det, None, llm_client=mock)
    suggestions = [i.suggestion for i in report.items]
    assert any("LLM:" in s for s in suggestions)


def test_llm_failure_falls_back_to_template():
    """If LLM returns malformed JSON, template feedback is preserved."""
    det = _det_result(_fail_short_text())
    mock = MagicMock()
    mock.chat.return_value = "not valid json at all !!!"
    report = generate_feedback("sub-001", _fail_short_text(), det, None, llm_client=mock)
    # Should still have template feedback (fallback)
    assert report.has_feedback
    rule_ids = [i.rule_or_dimension for i in report.items]
    assert "word_count" in rule_ids
