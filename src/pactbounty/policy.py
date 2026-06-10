"""Local business policy checks for PactBounty.

Pre-payment gate: all checks must pass before a task can enter
"awaiting_human_approval" for payment. No real CAW calls made here.

PolicyResult holds per-check outcomes + overall decision.
run_policy_checks() is the single entry point.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from typing import Optional

from .caw.boundary import CAWBoundarySummary
from .models import BountyStatus, BountyTask


# ---------------------------------------------------------------------------
# Result types
# ---------------------------------------------------------------------------

@dataclass
class PolicyCheck:
    check_id: str
    passed: bool
    reason: str


@dataclass
class PolicyResult:
    task_id: str
    checks: list[PolicyCheck]
    allowed: bool        # True only when ALL checks pass
    block_reason: str    # First failing reason, or "" if allowed

    def summary(self) -> dict:
        return {
            "task_id": self.task_id,
            "allowed": self.allowed,
            "block_reason": self.block_reason,
            "checks": [
                {"check_id": c.check_id, "passed": c.passed, "reason": c.reason}
                for c in self.checks
            ],
        }

    @property
    def failed_checks(self) -> list[PolicyCheck]:
        return [c for c in self.checks if not c.passed]


# ---------------------------------------------------------------------------
# Individual checks
# ---------------------------------------------------------------------------

def _check_acceptance(acceptance_passed: bool) -> PolicyCheck:
    return PolicyCheck(
        check_id="acceptance_passed",
        passed=acceptance_passed,
        reason=(
            "Acceptance checks passed."
            if acceptance_passed
            else "Task has not passed acceptance — payment blocked until acceptance is confirmed."
        ),
    )


def _check_human_confirmation(human_confirmed: bool) -> PolicyCheck:
    return PolicyCheck(
        check_id="human_confirmed",
        passed=human_confirmed,
        reason=(
            "Human confirmation received."
            if human_confirmed
            else "Payment requires explicit human confirmation — not yet received."
        ),
    )


def _check_not_already_settled(task: BountyTask) -> PolicyCheck:
    already = task.status == BountyStatus.SETTLED
    return PolicyCheck(
        check_id="not_already_settled",
        passed=not already,
        reason=(
            "Task is not yet settled."
            if not already
            else f"Task is already '{task.status.value}' — duplicate payment blocked."
        ),
    )


def _check_amount(task_amount: str, requested_amount: str) -> PolicyCheck:
    try:
        task_dec = Decimal(task_amount)
        req_dec = Decimal(requested_amount)
        # Allow quality-adjusted payout: requested must be > 0 and <= task base amount
        passed = Decimal("0") < req_dec <= task_dec
    except InvalidOperation:
        return PolicyCheck(
            check_id="amount_consistent",
            passed=False,
            reason=f"Invalid decimal: task='{task_amount}' requested='{requested_amount}'.",
        )
    return PolicyCheck(
        check_id="amount_consistent",
        passed=passed,
        reason=(
            f"Amount '{requested_amount}' is within task base '{task_amount}'."
            if passed
            else (
                f"Amount out of bounds: requested='{requested_amount}', "
                f"base='{task_amount}'. Must be > 0 and <= base."
            )
        ),
    )


def _check_recipient(registered_recipient: str, requested_recipient: str) -> PolicyCheck:
    passed = registered_recipient.strip().lower() == requested_recipient.strip().lower()
    return PolicyCheck(
        check_id="recipient_consistent",
        passed=passed,
        reason=(
            "Recipient address matches task record."
            if passed
            else (
                f"Address mismatch: registered='{registered_recipient}', "
                f"requested='{requested_recipient}'."
            )
        ),
    )


def _check_chain_token(
    task_chain: str, task_token: str,
    requested_chain: str, requested_token: str,
) -> PolicyCheck:
    chain_ok = task_chain.strip().upper() == requested_chain.strip().upper()
    token_ok = task_token.strip().upper() == requested_token.strip().upper()
    passed = chain_ok and token_ok
    if passed:
        reason = f"Chain '{requested_chain}' and token '{requested_token}' match task record."
    elif not chain_ok:
        reason = f"Chain mismatch: task='{task_chain}', requested='{requested_chain}'."
    else:
        reason = f"Token mismatch: task='{task_token}', requested='{requested_token}'."
    return PolicyCheck(check_id="chain_token_consistent", passed=passed, reason=reason)


def _check_caw_boundary(boundary: Optional[CAWBoundarySummary]) -> PolicyCheck:
    if boundary is None:
        return PolicyCheck(
            check_id="caw_boundary_available",
            passed=False,
            reason="No CAW boundary evidence — cannot verify fund-side authorisation.",
        )
    if boundary.pact is None or boundary.pact.final_status != "active":
        status = boundary.pact.final_status if boundary.pact else "missing"
        return PolicyCheck(
            check_id="caw_boundary_available",
            passed=False,
            reason=f"Pact final_status='{status}' — expected 'active'.",
        )
    return PolicyCheck(
        check_id="caw_boundary_available",
        passed=True,
        reason=f"CAW boundary: pact='{boundary.pact.pact_id}' status='active'.",
    )


def _check_denial_risk(boundary: Optional[CAWBoundarySummary], amount: str) -> PolicyCheck:
    if boundary is None or boundary.denial is None:
        return PolicyCheck(
            check_id="no_denial_risk",
            passed=True,
            reason="No denial evidence — no policy denial risk signal detected.",
        )
    limit = boundary.denial.policy_deny_limit
    if limit:
        try:
            if Decimal(amount) > Decimal(limit):
                return PolicyCheck(
                    check_id="no_denial_risk",
                    passed=False,
                    reason=(
                        f"Requested amount {amount} exceeds known policy deny limit {limit}. "
                        "Manual review required."
                    ),
                )
        except InvalidOperation:
            pass
    return PolicyCheck(
        check_id="no_denial_risk",
        passed=True,
        reason=f"Amount {amount} is within known policy limit ({limit}).",
    )


# ---------------------------------------------------------------------------
# Main entry point
# ---------------------------------------------------------------------------

def run_policy_checks(
    task: BountyTask,
    acceptance_passed: bool,
    human_confirmed: bool,
    requested_amount: str,
    registered_recipient: str,
    requested_recipient: str,
    requested_chain: str,
    requested_token: str,
    boundary: Optional[CAWBoundarySummary] = None,
) -> PolicyResult:
    """Run all pre-payment policy checks.

    Args:
        task: The BountyTask being settled.
        acceptance_passed: Whether acceptance report overall_passed=True.
        human_confirmed: Whether a human has explicitly confirmed payment.
        requested_amount: Decimal string amount to pay.
        registered_recipient: Address on record when task was created.
        requested_recipient: Address supplied in the payment request.
        requested_chain: Chain for this payment.
        requested_token: Token for this payment.
        boundary: CAWBoundarySummary (REPLAY or STUB) for CAW evidence check.

    Returns PolicyResult with allowed=True only if ALL checks pass.
    No CAW writes. No Pact creation. No transfer.
    """
    checks = [
        _check_acceptance(acceptance_passed),
        _check_human_confirmation(human_confirmed),
        _check_not_already_settled(task),
        _check_amount(task.amount, requested_amount),
        _check_recipient(registered_recipient, requested_recipient),
        _check_chain_token(task.chain_id, task.token_id, requested_chain, requested_token),
        _check_caw_boundary(boundary),
        _check_denial_risk(boundary, requested_amount),
    ]

    allowed = all(c.passed for c in checks)
    block_reason = "" if allowed else next(c for c in checks if not c.passed).reason

    return PolicyResult(
        task_id=task.task_id,
        checks=checks,
        allowed=allowed,
        block_reason=block_reason,
    )
