"""Quality score computation for PactBounty.

Computes a combined quality score from an AcceptanceReport.
Used to produce a quality-adjusted payment suggestion (not a final decision).

Formula:
  det_score  = passed_det_checks / total_det_checks         (deterministic)
  sem_score  = mean(d.score for d in semantic.dimensions)   (semantic)
  combined   = 0.40 * det_score + 0.60 * sem_score

If no semantic result, combined = det_score only.
If acceptance_report.overall_passed is False, raises QualityScoreError.

All arithmetic uses Decimal — no float.
Amounts use 6 decimal places (sufficient for 0.001 SETH scale).
suggested_payout is clamped to [0, base_amount].

No CAW. No Pact. No transfer. No Streamlit.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import ROUND_DOWN, Decimal, InvalidOperation
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .acceptance.report import AcceptanceReport

_DET_WEIGHT = Decimal("0.40")
_SEM_WEIGHT = Decimal("0.60")
_PLACES = Decimal("0.000001")   # 6 dp for SETH amounts
_SCORE_PLACES = Decimal("0.001")  # 3 dp for scores


class QualityScoreError(Exception):
    """Raised when quality score cannot be computed (e.g. acceptance failed)."""


@dataclass
class QualityScore:
    """Quality score derived from an AcceptanceReport.

    All numeric fields are Decimal strings for safe JSON / display.
    """
    raw_score: Decimal      # combined score, 0.000–1.000
    det_score: Decimal      # deterministic component
    sem_score: Decimal      # semantic component (0 if no semantic result)
    det_passed: int
    det_total: int

    def pct(self) -> str:
        """Return e.g. '92.80%'"""
        return f"{self.raw_score * 100:.2f}%"

    def suggested_payout(self, base_amount: str) -> str:
        """Return suggested payout as decimal string, clamped to [0, base_amount]."""
        try:
            base = Decimal(base_amount)
            payout = (base * self.raw_score).quantize(_PLACES, rounding=ROUND_DOWN)
            if payout < Decimal("0"):
                payout = Decimal("0")
            if payout > base:
                payout = base.quantize(_PLACES, rounding=ROUND_DOWN)
            return str(payout)
        except InvalidOperation as e:
            raise QualityScoreError(f"Invalid base_amount '{base_amount}': {e}") from e

    def holdback(self, base_amount: str) -> str:
        """Return holdback = base - suggested_payout as decimal string."""
        try:
            base = Decimal(base_amount)
            payout = Decimal(self.suggested_payout(base_amount))
            result = (base - payout).quantize(_PLACES, rounding=ROUND_DOWN)
            if result < Decimal("0"):
                result = Decimal("0")
            return str(result)
        except InvalidOperation as e:
            raise QualityScoreError(f"Holdback computation failed: {e}") from e

    def as_dict(self) -> dict:
        return {
            "raw_score": str(self.raw_score),
            "pct": self.pct(),
            "det_score": str(self.det_score),
            "sem_score": str(self.sem_score),
            "det_passed": self.det_passed,
            "det_total": self.det_total,
        }


def compute_quality_score(report: "AcceptanceReport") -> QualityScore:
    """Compute quality score from an AcceptanceReport.

    Raises:
        QualityScoreError: if report.overall_passed is False.
    """
    if not report.overall_passed:
        raise QualityScoreError(
            "Cannot compute quality score: acceptance report did not pass."
        )

    # Deterministic component
    det = report.deterministic
    if det is None:
        det_score = Decimal("0")
        det_passed = 0
        det_total = 0
    else:
        det_total = len(det.checks)
        det_passed = sum(1 for c in det.checks if c.passed)
        if det_total == 0:
            det_score = Decimal("0")
        else:
            det_score = Decimal(det_passed) / Decimal(det_total)

    # Semantic component
    sem = report.semantic
    if sem is None or not sem.dimensions:
        # No semantic result — weight everything on deterministic
        combined = det_score
        sem_score = Decimal("0")
        weight_det = Decimal("1")
        weight_sem = Decimal("0")
    else:
        scores = [Decimal(str(d.score)) for d in sem.dimensions]
        sem_score = sum(scores) / Decimal(len(scores))
        weight_det = _DET_WEIGHT
        weight_sem = _SEM_WEIGHT
        combined = weight_det * det_score + weight_sem * sem_score

    # Clamp to [0, 1] and round to 3dp
    combined = combined.quantize(_SCORE_PLACES, rounding=ROUND_DOWN)
    if combined < Decimal("0"):
        combined = Decimal("0")
    if combined > Decimal("1"):
        combined = Decimal("1")

    det_score_r = det_score.quantize(_SCORE_PLACES, rounding=ROUND_DOWN)
    sem_score_r = sem_score.quantize(_SCORE_PLACES, rounding=ROUND_DOWN)

    return QualityScore(
        raw_score=combined,
        det_score=det_score_r,
        sem_score=sem_score_r,
        det_passed=det_passed,
        det_total=det_total,
    )
