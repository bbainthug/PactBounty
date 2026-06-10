"""Unit tests for milestone-based payout computation."""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path

import pytest

from pactbounty.acceptance.report import generate_report
from pactbounty.acceptance.semantic import DIMENSIONS, DimensionResult, SemanticResult
from pactbounty.quality import (
    MilestonePayoutError,
    MilestonePayoutResult,
    QualityScoreError,
    _MILESTONE_DEFS,
    compute_milestone_payout,
    compute_quality_score,
)

SAMPLES = Path(__file__).parent.parent / "samples" / "reports"


def _sem_pass(score: float = 0.88) -> SemanticResult:
    dims = [DimensionResult(d, True, score, f"pass:{d}") for d in DIMENSIONS]
    return SemanticResult("v2", dims, True, "mock", "brief.md")


def _sem_fail() -> SemanticResult:
    dims = [DimensionResult(d, False, 0.2, f"fail:{d}") for d in DIMENSIONS]
    return SemanticResult("v1", dims, False, "mock", "brief.md")


def _sem_partial(failed_dims: list[str]) -> SemanticResult:
    dims = [
        DimensionResult(d, d not in failed_dims, 0.9 if d not in failed_dims else 0.2,
                        f"{'pass' if d not in failed_dims else 'fail'}:{d}")
        for d in DIMENSIONS
    ]
    overall = all(d.passed for d in dims)
    return SemanticResult("v2-partial", dims, overall, "mock", "brief.md")


def _v2_report(sem_score: float = 0.88):
    text = (SAMPLES / "demo_v2_report.md").read_text(encoding="utf-8")
    return generate_report("v2", "v2", text, semantic_result=_sem_pass(sem_score))


def _v1_report():
    text = (SAMPLES / "demo_v1_report.md").read_text(encoding="utf-8")
    return generate_report("v1", "v1", text, semantic_result=_sem_fail())


def _v2_partial_report(failed_dims: list[str]):
    """v2 text (passes deterministic) but some semantic dims fail."""
    text = (SAMPLES / "demo_v2_report.md").read_text(encoding="utf-8")
    sem = _sem_partial(failed_dims)
    # Force overall_passed=True by making semantic pass overall (for partial test we
    # want a report where all det pass but some sem milestone dims fail)
    from pactbounty.acceptance.semantic import SemanticResult as SR
    passed_sem = SR(
        submission_id="v2-partial",
        dimensions=sem.dimensions,
        overall_passed=True,   # overall passes even if individual dims vary
        llm_model="mock",
        reference_brief_used="brief.md",
    )
    return generate_report("v2-partial", "v2", text, semantic_result=passed_sem)


# ---------------------------------------------------------------------------
# Milestone definitions
# ---------------------------------------------------------------------------

def test_milestone_weights_sum_to_1():
    total = sum(w for _, _, w in _MILESTONE_DEFS)
    assert total == Decimal("1.00")


def test_milestone_count():
    assert len(_MILESTONE_DEFS) == 5


# ---------------------------------------------------------------------------
# v2 demo: all milestones pass → ratio = 1.0
# ---------------------------------------------------------------------------

def test_v2_all_milestones_pass():
    result = compute_milestone_payout(_v2_report())
    assert result.payout_ratio == Decimal("1.0000")
    assert len(result.passed_milestones()) == 5
    assert len(result.failed_milestones()) == 0


def test_v2_suggested_payout_equals_base():
    result = compute_milestone_payout(_v2_report())
    assert result.suggested_payout("0.001") == "0.001000"


def test_v2_holdback_is_zero():
    result = compute_milestone_payout(_v2_report())
    assert result.holdback("0.001") == "0.000000"


def test_v2_payout_pct():
    result = compute_milestone_payout(_v2_report())
    assert result.payout_pct() == "100.00%"


# ---------------------------------------------------------------------------
# Partial pass: one semantic milestone fails → ratio drops
# ---------------------------------------------------------------------------

def test_partial_fail_reduces_payout():
    # mechanism_explanation fails → weight 0.10 lost → ratio = 0.90
    result = compute_milestone_payout(_v2_partial_report(["mechanism_explanation"]))
    assert result.payout_ratio == Decimal("0.9000")
    assert result.suggested_payout("0.001") == "0.000900"
    assert result.holdback("0.001") == "0.000100"


def test_two_milestones_fail():
    # mechanism_explanation + protocol_comparison fail → ratio = 0.80
    result = compute_milestone_payout(
        _v2_partial_report(["mechanism_explanation", "protocol_comparison"])
    )
    assert result.payout_ratio == Decimal("0.8000")


# ---------------------------------------------------------------------------
# Acceptance failure → error
# ---------------------------------------------------------------------------

def test_v1_fail_raises_error():
    with pytest.raises(MilestonePayoutError):
        compute_milestone_payout(_v1_report())


def test_quality_score_error_is_alias():
    with pytest.raises(QualityScoreError):
        compute_milestone_payout(_v1_report())


# ---------------------------------------------------------------------------
# Arithmetic correctness
# ---------------------------------------------------------------------------

def test_suggested_payout_leq_base():
    result = compute_milestone_payout(_v2_report())
    payout = Decimal(result.suggested_payout("0.001"))
    assert payout <= Decimal("0.001")


def test_holdback_plus_payout_equals_base():
    result = compute_milestone_payout(_v2_partial_report(["risk_specificity"]))
    base = "0.001"
    payout = Decimal(result.suggested_payout(base))
    holdback = Decimal(result.holdback(base))
    assert abs(payout + holdback - Decimal(base)) <= Decimal("0.000001")


def test_payout_is_decimal_string():
    result = compute_milestone_payout(_v2_report())
    payout = result.suggested_payout("0.001")
    assert isinstance(payout, str)
    Decimal(payout)   # must parse without error


def test_holdback_non_negative():
    result = compute_milestone_payout(_v2_partial_report(["factual_conflicts"]))
    assert Decimal(result.holdback("0.001")) >= Decimal("0")


def test_payout_ratio_is_decimal():
    result = compute_milestone_payout(_v2_report())
    assert isinstance(result.payout_ratio, Decimal)


# ---------------------------------------------------------------------------
# Backwards compat alias
# ---------------------------------------------------------------------------

def test_compute_quality_score_alias():
    result = compute_quality_score(_v2_report())
    assert isinstance(result, MilestonePayoutResult)


def test_as_dict_has_milestones():
    result = compute_milestone_payout(_v2_report())
    d = result.as_dict()
    assert "payout_ratio" in d
    assert "milestones" in d
    assert len(d["milestones"]) == 5
    for m in d["milestones"]:
        assert "id" in m and "weight" in m and "passed" in m
