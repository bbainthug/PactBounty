"""Milestone-based payout computation for PactBounty.

Replaces opaque continuous scoring with transparent, pre-defined milestone rules.
Each milestone has a public weight; AI/acceptance system only judges pass/fail per milestone;
amount is computed from public rules; human confirms; CAW enforces the boundary.

Milestone rules (total = 1.0):
  base_delivery       0.60  — all deterministic checks pass
  mechanism_explanation 0.10  — semantic dimension passed
  protocol_comparison   0.10  — semantic dimension passed
  risk_specificity      0.10  — semantic dimension passed
  factual_conflicts     0.10  — semantic dimension passed (no conflicts)

payout_ratio    = sum(weight for passed milestones)
suggested_payout = base_amount × payout_ratio   (Decimal, 6 dp, clamped ≤ base)
holdback         = base_amount - suggested_payout

If acceptance_report.overall_passed is False → raises MilestonePayoutError.
All arithmetic uses Decimal — no float.

No CAW. No Pact. No transfer. No Streamlit.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import ROUND_DOWN, Decimal, InvalidOperation
from typing import TYPE_CHECKING, List

if TYPE_CHECKING:
    from .acceptance.report import AcceptanceReport

_PLACES = Decimal("0.000001")       # 6 dp for SETH amounts
_RATIO_PLACES = Decimal("0.0001")   # 4 dp for ratios


class MilestonePayoutError(Exception):
    """Raised when milestone payout cannot be computed (e.g. acceptance failed)."""


# Keep old name as alias for backwards compat with existing tests/imports
QualityScoreError = MilestonePayoutError


@dataclass
class Milestone:
    """A single payout milestone."""
    id: str
    label: str
    weight: Decimal     # fraction of base amount (0–1)
    passed: bool
    reason: str


# Public milestone definitions — pre-defined, transparent, not computed dynamically
_MILESTONE_DEFS = [
    ("base_delivery",         "基础交付达标",   Decimal("0.60")),
    ("mechanism_explanation", "机制说明达标",   Decimal("0.10")),
    ("protocol_comparison",   "协议比较达标",   Decimal("0.10")),
    ("risk_specificity",      "风险分析达标",   Decimal("0.10")),
    ("factual_conflicts",     "无事实冲突",     Decimal("0.10")),
]

assert sum(w for _, _, w in _MILESTONE_DEFS) == Decimal("1.00"), "Milestone weights must sum to 1.0"


@dataclass
class MilestonePayoutResult:
    """Result of milestone-based payout computation."""
    milestones: List[Milestone]
    payout_ratio: Decimal       # 0.0000–1.0000
    base_amount_used: str       # for reference only

    def suggested_payout(self, base_amount: str) -> str:
        """Return suggested payout as decimal string, clamped to [0, base_amount]."""
        try:
            base = Decimal(base_amount)
            payout = (base * self.payout_ratio).quantize(_PLACES, rounding=ROUND_DOWN)
            if payout < Decimal("0"):
                payout = Decimal("0")
            if payout > base:
                payout = base.quantize(_PLACES, rounding=ROUND_DOWN)
            return str(payout)
        except InvalidOperation as e:
            raise MilestonePayoutError(f"Invalid base_amount '{base_amount}': {e}") from e

    def holdback(self, base_amount: str) -> str:
        """Return holdback = base - suggested_payout as decimal string."""
        try:
            base = Decimal(base_amount)
            payout = Decimal(self.suggested_payout(base_amount))
            result = (base - payout).quantize(_PLACES, rounding=ROUND_DOWN)
            if result < Decimal("0"):
                result = Decimal("0").quantize(_PLACES)
            return str(result)
        except InvalidOperation as e:
            raise MilestonePayoutError(f"Holdback computation failed: {e}") from e

    def payout_pct(self) -> str:
        """Return e.g. '100.00%' or '90.00%'"""
        return f"{self.payout_ratio * 100:.2f}%"

    def passed_milestones(self) -> List[Milestone]:
        return [m for m in self.milestones if m.passed]

    def failed_milestones(self) -> List[Milestone]:
        return [m for m in self.milestones if not m.passed]

    def as_dict(self) -> dict:
        return {
            "payout_ratio": str(self.payout_ratio),
            "payout_pct": self.payout_pct(),
            "milestones": [
                {
                    "id": m.id,
                    "label": m.label,
                    "weight": str(m.weight),
                    "passed": m.passed,
                    "reason": m.reason,
                }
                for m in self.milestones
            ],
        }


# Backwards-compatible alias so existing code using QualityScore still works
QualityScore = MilestonePayoutResult


def compute_milestone_payout(report: "AcceptanceReport") -> MilestonePayoutResult:
    """Compute milestone-based payout from an AcceptanceReport.

    Raises:
        MilestonePayoutError: if report.overall_passed is False.
    """
    if not report.overall_passed:
        raise MilestonePayoutError(
            "Cannot compute milestone payout: acceptance report did not pass."
        )

    # Build semantic dimension lookup
    sem_passed: dict[str, tuple[bool, str]] = {}
    if report.semantic and report.semantic.dimensions:
        for d in report.semantic.dimensions:
            sem_passed[d.dimension] = (d.passed, d.reason)

    # Evaluate base_delivery: all deterministic checks must pass
    det = report.deterministic
    det_all_pass = det is not None and all(c.passed for c in det.checks)
    if det is None:
        det_reason = "No deterministic checks available."
    elif det_all_pass:
        det_reason = f"All {len(det.checks)} deterministic checks passed."
    else:
        failed_ids = [c.rule_id for c in det.checks if not c.passed]
        det_reason = f"Failed checks: {', '.join(failed_ids)}."

    milestones: List[Milestone] = []
    for mid, label, weight in _MILESTONE_DEFS:
        if mid == "base_delivery":
            milestones.append(Milestone(
                id=mid, label=label, weight=weight,
                passed=det_all_pass, reason=det_reason,
            ))
        else:
            if mid in sem_passed:
                passed, reason = sem_passed[mid]
            else:
                passed, reason = False, f"Semantic dimension '{mid}' not evaluated."
            milestones.append(Milestone(
                id=mid, label=label, weight=weight,
                passed=passed, reason=reason[:200],
            ))

    payout_ratio = sum(m.weight for m in milestones if m.passed)
    payout_ratio = payout_ratio.quantize(_RATIO_PLACES, rounding=ROUND_DOWN)

    return MilestonePayoutResult(
        milestones=milestones,
        payout_ratio=payout_ratio,
        base_amount_used="",  # filled by caller
    )


# Keep old function name as alias
def compute_quality_score(report: "AcceptanceReport") -> MilestonePayoutResult:
    """Backwards-compatible alias for compute_milestone_payout."""
    return compute_milestone_payout(report)
