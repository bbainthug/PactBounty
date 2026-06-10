"""Unit tests for quality score computation."""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path

import pytest

from pactbounty.acceptance.deterministic import AcceptanceConfig, run_all_checks
from pactbounty.acceptance.report import generate_report
from pactbounty.acceptance.semantic import DIMENSIONS, DimensionResult, SemanticResult
from pactbounty.quality import QualityScore, QualityScoreError, compute_quality_score

SAMPLES = Path(__file__).parent.parent / "samples" / "reports"


def _sem_pass(score: float = 0.88) -> SemanticResult:
    dims = [DimensionResult(d, True, score, f"pass:{d}") for d in DIMENSIONS]
    return SemanticResult("v2", dims, True, "mock", "brief.md")


def _sem_fail() -> SemanticResult:
    dims = [DimensionResult(d, False, 0.2, f"fail:{d}") for d in DIMENSIONS]
    return SemanticResult("v1", dims, False, "mock", "brief.md")


def _v2_report(sem_score: float = 0.88):
    text = (SAMPLES / "demo_v2_report.md").read_text(encoding="utf-8")
    return generate_report("v2", "v2", text, semantic_result=_sem_pass(sem_score))


def _v1_report():
    text = (SAMPLES / "demo_v1_report.md").read_text(encoding="utf-8")
    return generate_report("v1", "v1", text, semantic_result=_sem_fail())


# ---------------------------------------------------------------------------
# Basic computation
# ---------------------------------------------------------------------------

def test_quality_score_range_0_to_1():
    qs = compute_quality_score(_v2_report())
    assert Decimal("0") <= qs.raw_score <= Decimal("1")


def test_quality_score_is_decimal():
    qs = compute_quality_score(_v2_report())
    assert isinstance(qs.raw_score, Decimal)
    assert isinstance(qs.det_score, Decimal)
    assert isinstance(qs.sem_score, Decimal)


def test_v2_report_produces_valid_score():
    qs = compute_quality_score(_v2_report())
    # det: 6/6 = 1.0, sem: 0.88 → combined = 0.4*1.0 + 0.6*0.88 = 0.928
    assert qs.raw_score == Decimal("0.928")
    assert qs.det_score == Decimal("1.000")
    assert qs.det_passed == 6
    assert qs.det_total == 6


def test_sem_score_reflects_dim_scores():
    qs = compute_quality_score(_v2_report(sem_score=0.90))
    # combined = 0.4*1.0 + 0.6*0.9 = 0.940
    assert qs.raw_score == Decimal("0.940")


def test_v1_fail_raises_quality_score_error():
    with pytest.raises(QualityScoreError):
        compute_quality_score(_v1_report())


# ---------------------------------------------------------------------------
# Payout arithmetic
# ---------------------------------------------------------------------------

def test_suggested_payout_leq_base():
    qs = compute_quality_score(_v2_report())
    base = "0.001"
    payout = Decimal(qs.suggested_payout(base))
    assert payout <= Decimal(base)


def test_suggested_payout_gt_zero():
    qs = compute_quality_score(_v2_report())
    payout = Decimal(qs.suggested_payout("0.001"))
    assert payout > Decimal("0")


def test_holdback_plus_payout_equals_base():
    qs = compute_quality_score(_v2_report())
    base = "0.001"
    payout = Decimal(qs.suggested_payout(base))
    holdback = Decimal(qs.holdback(base))
    # allow 1 unit of last place due to rounding
    assert abs(payout + holdback - Decimal(base)) <= Decimal("0.000001")


def test_suggested_payout_uses_decimal_not_float():
    qs = compute_quality_score(_v2_report())
    result = qs.suggested_payout("0.001")
    assert isinstance(result, str)
    # Must parse as Decimal without error
    Decimal(result)


def test_holdback_non_negative():
    qs = compute_quality_score(_v2_report())
    holdback = Decimal(qs.holdback("0.001"))
    assert holdback >= Decimal("0")


def test_payout_clamped_to_base_when_score_is_1():
    # Manually create a perfect score
    qs = QualityScore(
        raw_score=Decimal("1.000"),
        det_score=Decimal("1.000"),
        sem_score=Decimal("1.000"),
        det_passed=6,
        det_total=6,
    )
    payout = Decimal(qs.suggested_payout("0.001"))
    assert payout <= Decimal("0.001")


def test_demo_v2_known_values():
    """v2 demo sample: det 6/6=1.0, sem mean=0.88 → score=0.928, payout=0.000928."""
    qs = compute_quality_score(_v2_report(0.88))
    assert qs.raw_score == Decimal("0.928")
    assert qs.suggested_payout("0.001") == "0.000928"
    assert qs.holdback("0.001") == "0.000072"


def test_pct_format():
    qs = compute_quality_score(_v2_report())
    assert qs.pct() == "92.80%"


def test_no_float_in_output():
    qs = compute_quality_score(_v2_report())
    for val in [qs.raw_score, qs.det_score, qs.sem_score]:
        assert isinstance(val, Decimal), f"Expected Decimal, got {type(val)}"
