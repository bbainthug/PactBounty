"""Phase 0 evidence replay for fund-side verification.

Loads Phase 0 evidence via the CAW boundary (REPLAY mode) and cross-checks
it against local settlement and policy records. No real CAW calls.

ReplayReport summarises the replay outcome for each evidence type.
run_replay() is the single entry point.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from .caw.boundary import (
    BoundaryMode,
    CAWBoundarySummary,
    load_boundary,
)
from .settlement import SettlementIntent, SettlementRegistry


_PHASE0_RESULTS = Path(__file__).parent.parent.parent / "phase0" / "results"


# ---------------------------------------------------------------------------
# Result types
# ---------------------------------------------------------------------------

@dataclass
class ReplayCheck:
    check_id: str
    passed: bool
    reason: str
    evidence_source: str   # file name or "stub"


@dataclass
class ReplayReport:
    mode: str
    checks: list[ReplayCheck]
    overall_consistent: bool
    authorization_mode: str    # "CAW_PACT" if pact was active, else "UNKNOWN"
    summary_lines: list[str] = field(default_factory=list)

    def summary(self) -> dict:
        return {
            "mode": self.mode,
            "overall_consistent": self.overall_consistent,
            "authorization_mode": self.authorization_mode,
            "checks": [
                {
                    "check_id": c.check_id,
                    "passed": c.passed,
                    "reason": c.reason,
                    "evidence_source": c.evidence_source,
                }
                for c in self.checks
            ],
        }

    def as_text(self) -> str:
        lines = [
            f"Fund-Side Replay Report [{self.mode.upper()}]",
            "=" * 56,
            f"Authorization Mode : {self.authorization_mode}",
            f"Overall Consistent : {'YES' if self.overall_consistent else 'NO'}",
            "",
        ]
        for c in self.checks:
            mark = "✓" if c.passed else "✗"
            lines.append(f"  {mark} {c.check_id}: {c.reason}")
        return "\n".join(lines)


# ---------------------------------------------------------------------------
# Individual replay checks
# ---------------------------------------------------------------------------

def _replay_wallet(boundary: CAWBoundarySummary) -> ReplayCheck:
    w = boundary.wallet
    if w is None:
        return ReplayCheck("wallet_smoke", False, "No wallet evidence.", "missing")
    passed = w.smoke_overall == "PASS"
    return ReplayCheck(
        "wallet_smoke",
        passed,
        f"Wallet {w.wallet_uuid} smoke={w.smoke_overall} balance={w.balance}.",
        "read_only_smoke.json",
    )


def _replay_pact(boundary: CAWBoundarySummary) -> ReplayCheck:
    p = boundary.pact
    if p is None:
        return ReplayCheck("pact_active", False, "No pact evidence.", "missing")
    passed = p.final_status == "active"
    return ReplayCheck(
        "pact_active",
        passed,
        f"Pact {p.pact_id} final_status={p.final_status}.",
        "pact_approval_check.json",
    )


def _replay_transfer(boundary: CAWBoundarySummary) -> ReplayCheck:
    t = boundary.transfer
    if t is None:
        return ReplayCheck("transfer_ok", False, "No transfer evidence.", "missing")
    passed = t.sdk_call_status == "ok"
    return ReplayCheck(
        "transfer_ok",
        passed,
        (
            f"Transfer request_id={t.request_id} cobo_tx={t.cobo_transaction_id} "
            f"amount={t.amount} status={t.sdk_call_status}."
        ),
        "positive_policy_transfer.json",
    )


def _replay_tracking(boundary: CAWBoundarySummary) -> ReplayCheck:
    tr = boundary.tracking
    if tr is None:
        return ReplayCheck("tracking_confirmed", False, "No tracking evidence.", "missing")
    passed = tr.tracking_status == "confirmed" and bool(tr.transaction_hash)
    return ReplayCheck(
        "tracking_confirmed",
        passed,
        (
            f"Tracking status={tr.tracking_status} "
            f"hash={tr.transaction_hash} "
            f"explorer={tr.explorer_url}."
        ),
        "transaction_tracking_positive.json",
    )


def _replay_denial(boundary: CAWBoundarySummary) -> ReplayCheck:
    d = boundary.denial
    if d is None:
        return ReplayCheck("denial_recorded", False, "No denial evidence.", "missing")
    passed = d.negative_test_passed is True
    return ReplayCheck(
        "denial_recorded",
        passed,
        (
            f"Policy denial test passed={d.negative_test_passed} "
            f"code={d.denial_code} "
            f"amount_attempted={d.amount_attempted} "
            f"limit={d.policy_deny_limit}."
        ),
        "negative_policy_transfer.json",
    )


def _replay_revoke(boundary: CAWBoundarySummary) -> ReplayCheck:
    r = boundary.revoke
    if r is None:
        return ReplayCheck("revoke_recorded", False, "No revoke evidence.", "missing")
    # "requires_owner" is expected — not an error
    recorded = r.revoke_status in ("ok", "requires_owner", "error", "unknown")
    return ReplayCheck(
        "revoke_recorded",
        recorded,
        (
            f"Pact {r.pact_id} revoke_status={r.revoke_status} "
            f"post_status={r.post_revoke_pact_status}. "
            + ("Note: 'requires_owner' is expected — only the human owner can revoke."
               if r.revoke_status == "requires_owner" else "")
        ),
        "phase0_summary.json",
    )


def _replay_local_consistency(
    boundary: CAWBoundarySummary,
    intent: Optional[SettlementIntent],
) -> ReplayCheck:
    """Cross-check local settlement intent against Phase 0 transfer evidence."""
    if intent is None:
        return ReplayCheck(
            "local_consistency",
            True,
            "No local settlement intent to cross-check (replay-only mode).",
            "n/a",
        )
    t = boundary.transfer
    if t is None:
        return ReplayCheck(
            "local_consistency", False, "No transfer evidence to compare against.", "missing"
        )
    amount_match = intent.amount == t.amount
    chain_match = intent.chain_id.upper() == t.chain_id.upper()
    token_match = intent.token_id.upper() == t.token_id.upper()
    passed = amount_match and chain_match and token_match
    return ReplayCheck(
        "local_consistency",
        passed,
        (
            f"Local intent: amount={intent.amount} chain={intent.chain_id} token={intent.token_id}. "
            f"Phase0 evidence: amount={t.amount} chain={t.chain_id} token={t.token_id}. "
            f"Consistent={passed}."
        ),
        "positive_policy_transfer.json",
    )


# ---------------------------------------------------------------------------
# Main entry point
# ---------------------------------------------------------------------------

def run_replay(
    mode: BoundaryMode = BoundaryMode.REPLAY,
    results_dir: Optional[Path] = None,
    intent: Optional[SettlementIntent] = None,
    boundary: Optional[CAWBoundarySummary] = None,
) -> ReplayReport:
    """Run fund-side replay verification against Phase 0 evidence.

    Args:
        mode: REPLAY (default) or STUB.
        results_dir: Path to Phase 0 results (REPLAY mode only).
        intent: Optional local SettlementIntent for consistency check.
        boundary: Pre-loaded boundary (skip file loading if provided).

    Returns:
        ReplayReport with per-check outcomes and authorization_mode.

    No real CAW calls. No new Pact. No transfer. No API key printed.
    """
    if boundary is None:
        boundary = load_boundary(mode=mode, results_dir=results_dir)

    checks = [
        _replay_wallet(boundary),
        _replay_pact(boundary),
        _replay_transfer(boundary),
        _replay_tracking(boundary),
        _replay_denial(boundary),
        _replay_revoke(boundary),
        _replay_local_consistency(boundary, intent),
    ]

    overall = all(c.passed for c in checks)

    # Determine authorization mode
    auth_mode = "UNKNOWN"
    if boundary.pact and boundary.pact.final_status == "active":
        auth_mode = "CAW_PACT"

    return ReplayReport(
        mode=boundary.mode.value,
        checks=checks,
        overall_consistent=overall,
        authorization_mode=auth_mode,
    )
