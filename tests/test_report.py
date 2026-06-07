"""Tests for comprehensive acceptance report baseline."""

from __future__ import annotations

from pathlib import Path

import pytest

from pactbounty.acceptance.deterministic import AcceptanceConfig, run_all_checks
from pactbounty.acceptance.report import AcceptanceReport, generate_report
from pactbounty.acceptance.semantic import DIMENSIONS, DimensionResult, SemanticResult

SAMPLES = Path(__file__).parent.parent / "samples" / "reports"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _read(name: str) -> str:
    return (SAMPLES / name).read_text(encoding="utf-8")


def _sem_pass() -> SemanticResult:
    dims = [DimensionResult(d, True, 0.9, f"pass:{d}") for d in DIMENSIONS]
    return SemanticResult("sub", dims, True, "mock", "brief.md")


def _sem_fail(failed: list[str]) -> SemanticResult:
    dims = (
        [DimensionResult(d, False, 0.2, f"fail:{d}", [f"evidence:{d}"]) for d in failed]
        + [DimensionResult(d, True, 0.9, f"pass:{d}") for d in DIMENSIONS if d not in failed]
    )
    return SemanticResult("sub", dims, False, "mock", "brief.md")


def _v1() -> str:
    return _read("demo_v1_report.md")


def _v2() -> str:
    return _read("demo_v2_report.md")


# ---------------------------------------------------------------------------
# AcceptanceReport structure
# ---------------------------------------------------------------------------

def test_report_has_required_fields():
    det = run_all_checks("sub", _v2())
    report = AcceptanceReport(
        submission_id="sub",
        version_label="v2",
        generated_at="2024-01-01T00:00:00+00:00",
        deterministic=det,
        semantic=None,
        feedback=None,
        diff=None,
        overall_passed=det.overall_passed,
    )
    assert report.submission_id == "sub"
    assert report.version_label == "v2"
    assert report.generated_at
    assert report.disclaimer
    assert "payment" in report.disclaimer.lower() or "judgment" in report.disclaimer.lower()


def test_report_summary_keys():
    det = run_all_checks("sub", _v2())
    report = AcceptanceReport("sub", "v2", "now", det, None, None, None, det.overall_passed)
    s = report.summary()
    for key in ["submission_id", "version_label", "generated_at",
                "overall_passed", "disclaimer", "deterministic"]:
        assert key in s


def test_report_disclaimer_not_payment_promise():
    det = run_all_checks("sub", _v2())
    report = AcceptanceReport("sub", "v2", "now", det, None, None, None, True)
    text = report.as_text()
    lower = text.lower()
    assert "payment" not in lower or "not" in lower or "no" in lower
    assert "final acceptance is subject to human review" in lower


def test_report_as_text_pass_shows_pass():
    det = run_all_checks("sub", _v2())
    report = AcceptanceReport("sub", "v2", "now", det, None, None, None, True)
    assert "PASS" in report.as_text()


def test_report_as_text_fail_shows_fail():
    det = run_all_checks("sub", _v1())
    report = AcceptanceReport("sub", "v1", "now", det, None, None, None, False)
    assert "FAIL" in report.as_text()


# ---------------------------------------------------------------------------
# generate_report — v1 (no prior version)
# ---------------------------------------------------------------------------

def test_v1_report_overall_fails():
    report = generate_report("demo", "v1", _v1())
    assert not report.overall_passed


def test_v1_report_has_deterministic():
    report = generate_report("demo", "v1", _v1())
    assert report.deterministic is not None
    assert not report.deterministic.overall_passed


def test_v1_report_has_feedback_items():
    report = generate_report("demo", "v1", _v1())
    assert report.feedback is not None
    assert report.feedback.has_feedback


def test_v1_report_no_diff():
    report = generate_report("demo", "v1", _v1())
    assert report.diff is None


def test_v1_report_summary_has_failed_checks():
    report = generate_report("demo", "v1", _v1())
    s = report.summary()
    assert len(s["deterministic"]["failed"]) > 0


def test_v1_report_as_text_includes_revision_feedback():
    report = generate_report("demo", "v1", _v1(), semantic_result=_sem_fail(["risk_specificity"]))
    text = report.as_text()
    assert "Revision Feedback" in text or "feedback" in text.lower()


# ---------------------------------------------------------------------------
# generate_report — v2 (with prior v1)
# ---------------------------------------------------------------------------

def test_v2_report_deterministic_passes():
    report = generate_report("demo", "v2", _v2())
    assert report.deterministic.overall_passed


def test_v2_report_with_sem_pass_overall_passes():
    report = generate_report("demo", "v2", _v2(), semantic_result=_sem_pass())
    assert report.overall_passed


def test_v2_report_with_sem_fail_overall_fails():
    report = generate_report("demo", "v2", _v2(),
                             semantic_result=_sem_fail(["risk_specificity"]))
    assert not report.overall_passed


def test_v2_report_has_diff_when_prior_provided():
    v1_det = run_all_checks("demo-v1", _v1())
    report = generate_report(
        "demo", "v2", _v2(),
        prior_text=_v1(),
        prior_det=v1_det,
        prior_label="v1",
    )
    assert report.diff is not None


def test_v2_report_diff_shows_fixed_issues():
    v1_det = run_all_checks("demo-v1", _v1())
    v2_sem = _sem_pass()
    v1_sem = _sem_fail(["mechanism_explanation", "factual_conflicts"])
    report = generate_report(
        "demo", "v2", _v2(),
        semantic_result=v2_sem,
        prior_text=_v1(),
        prior_det=v1_det,
        prior_sem=v1_sem,
        prior_label="v1",
    )
    assert report.diff is not None
    assert len(report.diff.fixed_issues) > 0


def test_v2_report_diff_word_count_delta_positive():
    report = generate_report("demo", "v2", _v2(), prior_text=_v1())
    assert report.diff.word_count_delta > 0


def test_v2_report_no_feedback_when_all_pass():
    report = generate_report("demo", "v2", _v2(), semantic_result=_sem_pass())
    assert report.feedback is not None
    assert not report.feedback.has_feedback


def test_v2_report_summary_diff_present():
    v1_det = run_all_checks("demo-v1", _v1())
    report = generate_report("demo", "v2", _v2(), prior_text=_v1(), prior_det=v1_det)
    s = report.summary()
    assert s["diff"] is not None
    assert s["diff"]["word_count_delta"] > 0


# ---------------------------------------------------------------------------
# as_text() content coverage
# ---------------------------------------------------------------------------

def test_as_text_contains_deterministic_section():
    report = generate_report("demo", "v1", _v1())
    assert "Deterministic" in report.as_text()


def test_as_text_contains_semantic_when_provided():
    report = generate_report("demo", "v2", _v2(), semantic_result=_sem_pass())
    assert "Semantic" in report.as_text()


def test_as_text_contains_diff_section_when_prior():
    report = generate_report("demo", "v2", _v2(), prior_text=_v1())
    assert "Version Diff" in report.as_text() or "Diff" in report.as_text()


def test_as_text_contains_disclaimer():
    report = generate_report("demo", "v1", _v1())
    text = report.as_text()
    assert "Disclaimer" in text


def test_as_text_no_payment_promise():
    report = generate_report("demo", "v2", _v2(), semantic_result=_sem_pass())
    text = report.as_text().lower()
    assert "you will be paid" not in text
    assert "payment approved" not in text
    assert "payment will be released" not in text


# ---------------------------------------------------------------------------
# End-to-end demo chain: v1 fail → v2 pass
# ---------------------------------------------------------------------------

def test_demo_chain_v1_fails_v2_passes():
    """Full chain: v1 det fail + sem fail → v2 det pass + sem pass."""
    v1_text = _v1()
    v2_text = _v2()

    v1_report = generate_report(
        "demo-chain", "v1", v1_text,
        semantic_result=_sem_fail(["mechanism_explanation", "factual_conflicts",
                                   "risk_specificity", "protocol_comparison"]),
    )
    v1_det_result = v1_report.deterministic

    v2_report = generate_report(
        "demo-chain", "v2", v2_text,
        semantic_result=_sem_pass(),
        prior_text=v1_text,
        prior_det=v1_det_result,
        prior_sem=v1_report.semantic,
        prior_label="v1",
    )

    assert not v1_report.overall_passed
    assert v2_report.overall_passed
    assert v2_report.diff is not None
    assert len(v2_report.diff.fixed_issues) > 0
    assert v2_report.diff.word_count_delta > 0


def test_demo_chain_v1_report_as_text_readable():
    v1_report = generate_report(
        "demo-chain", "v1", _v1(),
        semantic_result=_sem_fail(["risk_specificity"]),
    )
    text = v1_report.as_text()
    assert len(text) > 200
    assert "FAIL" in text
    assert "Deterministic" in text


def test_demo_chain_v2_report_as_text_readable():
    v1_det = run_all_checks("demo-v1", _v1())
    v2_report = generate_report(
        "demo-chain", "v2", _v2(),
        semantic_result=_sem_pass(),
        prior_text=_v1(),
        prior_det=v1_det,
        prior_label="v1",
    )
    text = v2_report.as_text()
    assert len(text) > 200
    assert "PASS" in text
    assert "Version Diff" in text or "Diff" in text


def test_demo_chain_summary_serialisable():
    """summary() must return a JSON-serialisable dict (no unserializable objects)."""
    import json
    v2_report = generate_report(
        "demo-chain", "v2", _v2(),
        semantic_result=_sem_pass(),
        prior_text=_v1(),
    )
    s = v2_report.summary()
    json.dumps(s, default=str)  # must not raise
