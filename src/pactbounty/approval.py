"""Payment proposal generation for PactBounty.

Generates a human-readable payment proposal after acceptance passes.
The proposal is for HUMAN REVIEW ONLY — it does not trigger any fund action.

Rules:
- Only generates if acceptance_passed=True.
- Never creates a settlement intent.
- Never triggers real CAW transfer.
- Includes task, amount, recipient, chain, token, acceptance evidence, policy summary.
- Marked clearly as requiring human confirmation.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional

from .acceptance.report import AcceptanceReport
from .caw.boundary import CAWBoundarySummary
from .models import BountyTask
from .policy import PolicyResult, run_policy_checks
from .quality import MilestonePayoutError, MilestonePayoutResult, compute_milestone_payout

# Keep old import names for backwards compat
QualityScoreError = MilestonePayoutError


_DISCLAIMER = (
    "This payment proposal is generated for human review only. "
    "It does NOT constitute an authorised payment instruction. "
    "No funds will be moved until a human explicitly confirms this proposal. "
    "Final decision rests with the human reviewer."
)


# ---------------------------------------------------------------------------
# Result types
# ---------------------------------------------------------------------------

class PaymentProposalError(Exception):
    """Raised when a payment proposal cannot be generated."""


@dataclass
class PaymentProposal:
    proposal_id: str
    task_id: str
    task_title: str
    amount: str                        # milestone-adjusted suggested payout (≤ base task.amount)
    token_id: str
    chain_id: str
    registered_recipient: str
    pact_id: Optional[str]
    acceptance_submission_id: str
    acceptance_passed: bool
    policy_allowed: bool
    policy_summary: list[dict]
    acceptance_evidence: dict         # abbreviated from AcceptanceReport.summary()
    generated_at: str
    disclaimer: str = _DISCLAIMER
    human_confirmed: bool = False     # starts False — set by explicit confirm step
    # Milestone-based payout fields
    payout_ratio: Optional[str] = None        # e.g. "1.0000" or "0.9000"
    payout_pct: Optional[str] = None          # e.g. "100.00%" or "90.00%"
    suggested_payout: Optional[str] = None    # e.g. "0.001000" or "0.000900"
    holdback: Optional[str] = None            # e.g. "0.000000" or "0.000100"
    milestone_breakdown: Optional[list] = None  # list of milestone dicts
    # Legacy aliases (kept for backwards compat, map to milestone fields)
    quality_score: Optional[str] = None   # same as payout_ratio
    quality_pct: Optional[str] = None     # same as payout_pct
    det_score: Optional[str] = None       # not used in milestone model
    sem_score: Optional[str] = None       # not used in milestone model

    def as_text(self) -> str:
        lines = [
            f"Payment Proposal — {self.proposal_id}",
            "=" * 60,
            f"Generated : {self.generated_at}",
            f"Status    : {'AWAITING HUMAN CONFIRMATION' if not self.human_confirmed else 'CONFIRMED (local only)'}",
            "",
            f"Task ID   : {self.task_id}",
            f"Title     : {self.task_title}",
            f"Amount    : {self.amount} {self.token_id}",
            f"Chain     : {self.chain_id}",
            f"Recipient : {self.registered_recipient}",
            f"Pact      : {self.pact_id or 'N/A'}",
            "",
            f"Acceptance: {'PASS' if self.acceptance_passed else 'FAIL'} "
            f"(submission={self.acceptance_submission_id})",
            f"Policy    : {'ALLOWED' if self.policy_allowed else 'BLOCKED'}",
            "",
            "─" * 60,
            f"DISCLAIMER: {self.disclaimer}",
        ]
        return "\n".join(lines)

    def summary(self) -> dict:
        d = {
            "proposal_id": self.proposal_id,
            "task_id": self.task_id,
            "task_title": self.task_title,
            "amount": self.amount,
            "token_id": self.token_id,
            "chain_id": self.chain_id,
            "registered_recipient": self.registered_recipient,
            "pact_id": self.pact_id,
            "acceptance_passed": self.acceptance_passed,
            "policy_allowed": self.policy_allowed,
            "human_confirmed": self.human_confirmed,
            "generated_at": self.generated_at,
            "disclaimer": self.disclaimer,
        }
        if self.payout_ratio is not None:
            d["payout_ratio"] = self.payout_ratio
            d["payout_pct"] = self.payout_pct
            d["suggested_payout"] = self.suggested_payout
            d["holdback"] = self.holdback
        if self.milestone_breakdown is not None:
            d["milestone_breakdown"] = self.milestone_breakdown
        return d


# ---------------------------------------------------------------------------
# Generator
# ---------------------------------------------------------------------------

def generate_payment_proposal(
    task: BountyTask,
    acceptance_report: AcceptanceReport,
    registered_recipient: str,
    boundary: Optional[CAWBoundarySummary] = None,
) -> PaymentProposal:
    """Generate a payment proposal for human review.

    Args:
        task: The BountyTask being settled.
        acceptance_report: Must have overall_passed=True.
        registered_recipient: Address on record.
        boundary: CAW boundary evidence (REPLAY or STUB).

    Raises:
        PaymentProposalError if acceptance failed or policy blocked.

    Returns:
        PaymentProposal — for human review only, no fund action.
    """
    if not acceptance_report.overall_passed:
        failed = (
            [c.rule_id for c in acceptance_report.deterministic.failed_checks]
            if acceptance_report.deterministic else []
        )
        raise PaymentProposalError(
            f"Cannot generate payment proposal: acceptance failed. "
            f"Failed checks: {failed}"
        )

    # Compute milestone-based payout
    try:
        milestone_result = compute_milestone_payout(acceptance_report)
        milestone_result.base_amount_used = task.amount
        suggested = milestone_result.suggested_payout(task.amount)
        holdback = milestone_result.holdback(task.amount)
    except MilestonePayoutError as e:
        raise PaymentProposalError(f"Milestone payout error: {e}") from e

    # Block if suggested payout is zero or negative
    from decimal import Decimal
    if Decimal(suggested) <= Decimal("0"):
        raise PaymentProposalError(
            f"Suggested payout is zero or negative ({suggested}) — payment blocked."
        )

    # Run policy checks using suggested_payout as the requested amount
    policy = run_policy_checks(
        task=task,
        acceptance_passed=True,
        human_confirmed=False,
        requested_amount=suggested,
        registered_recipient=registered_recipient,
        requested_recipient=registered_recipient,
        requested_chain=task.chain_id,
        requested_token=task.token_id,
        boundary=boundary,
    )

    # Policy must pass all checks EXCEPT human_confirmed (which is always False here)
    non_human_failures = [
        c for c in policy.failed_checks if c.check_id != "human_confirmed"
    ]
    if non_human_failures:
        raise PaymentProposalError(
            f"Cannot generate payment proposal: policy blocked. "
            f"Failures: {[(c.check_id, c.reason) for c in non_human_failures]}"
        )

    pact_id = boundary.pact.pact_id if (boundary and boundary.pact) else None
    now = datetime.now(timezone.utc).isoformat()

    return PaymentProposal(
        proposal_id=f"proposal-{task.task_id}-{now[:10]}",
        task_id=task.task_id,
        task_title=task.title,
        amount=suggested,              # milestone-adjusted suggested payout
        token_id=task.token_id,
        chain_id=task.chain_id,
        registered_recipient=registered_recipient,
        pact_id=pact_id,
        acceptance_submission_id=acceptance_report.submission_id,
        acceptance_passed=True,
        policy_allowed=True,
        policy_summary=[
            {"check_id": c.check_id, "passed": c.passed, "reason": c.reason}
            for c in policy.checks
            if c.check_id != "human_confirmed"
        ],
        acceptance_evidence={
            "submission_id": acceptance_report.submission_id,
            "overall_passed": acceptance_report.overall_passed,
            "det_passed": [c.rule_id for c in acceptance_report.deterministic.passed_checks]
            if acceptance_report.deterministic else [],
            "det_failed": [c.rule_id for c in acceptance_report.deterministic.failed_checks]
            if acceptance_report.deterministic else [],
        },
        generated_at=now,
        payout_ratio=str(milestone_result.payout_ratio),
        payout_pct=milestone_result.payout_pct(),
        suggested_payout=suggested,
        holdback=holdback,
        milestone_breakdown=[m.__dict__ | {"weight": str(m.weight)} for m in milestone_result.milestones],
        quality_score=str(milestone_result.payout_ratio),  # legacy alias
        quality_pct=milestone_result.payout_pct(),         # legacy alias
    )
