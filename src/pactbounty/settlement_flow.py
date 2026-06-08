"""Settlement flow — connects human confirmation to local settlement registry.

After a human confirms a PaymentProposal, this module:
1. Creates a settlement intent (idempotency key).
2. Simulates tracking result (using Phase 0 evidence in REPLAY/STUB mode).
3. Marks the intent confirmed/failed/manual_review.
4. Returns a FlowSettlementResult with receipt and audit summary.

No real CAW transfer. No new Pact. No Streamlit. No API key printed.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from .approval import PaymentProposal
from .caw.boundary import BoundaryMode, CAWBoundarySummary, load_boundary
from .models import BountyTask
from .policy import run_policy_checks
from .replay import run_replay
from .settlement import (
    DuplicateSettlementError,
    SettlementBlockedError,
    SettlementIntent,
    SettlementRegistry,
)
from .store import TaskStore


_PHASE0_RESULTS = Path(__file__).parent.parent.parent / "phase0" / "results"


# ---------------------------------------------------------------------------
# Result type
# ---------------------------------------------------------------------------

@dataclass
class FlowSettlementResult:
    task_id: str
    intent: Optional[SettlementIntent]
    receipt_summary: Optional[dict]
    audit_events: list[dict] = field(default_factory=list)
    replay_consistent: bool = False
    final_status: str = "unknown"
    error: Optional[str] = None

    def summary(self) -> dict:
        return {
            "task_id": self.task_id,
            "final_status": self.final_status,
            "replay_consistent": self.replay_consistent,
            "receipt": self.receipt_summary,
            "audit_count": len(self.audit_events),
            "error": self.error,
        }


# ---------------------------------------------------------------------------
# Settlement flow
# ---------------------------------------------------------------------------

def run_settlement_flow(
    proposal: PaymentProposal,
    store: TaskStore,
    task: Optional[BountyTask] = None,
    mode: BoundaryMode = BoundaryMode.STUB,
    results_dir: Optional[Path] = None,
    boundary: Optional[CAWBoundarySummary] = None,
    simulated_tx_hash: Optional[str] = None,
    simulated_cobo_tx_id: Optional[str] = None,
    simulate_failure: bool = False,
    simulate_manual_review: bool = False,
) -> FlowSettlementResult:
    """Run local settlement after human confirmation.

    Args:
        proposal: Confirmed PaymentProposal (human_confirmed must be True).
        store: TaskStore for persistence.
        task: BountyTask for full policy re-check (required for policy gate).
        mode: REPLAY (uses Phase 0 evidence) or STUB (in-memory).
        results_dir: Phase 0 results directory (REPLAY mode).
        boundary: Pre-loaded boundary (skips file loading).
        simulated_tx_hash: Tx hash for confirmed path (STUB/test only).
        simulated_cobo_tx_id: Cobo tx id for confirmed path (STUB/test only).
        simulate_failure: If True, simulate a failed settlement.
        simulate_manual_review: If True, route to manual review.

    Returns:
        FlowSettlementResult with receipt and audit summary.

    No real CAW writes. No new Pact. No transfer.
    """
    result = FlowSettlementResult(task_id=proposal.task_id, intent=None,
                                   receipt_summary=None, final_status="error")

    if not proposal.human_confirmed:
        result.error = "Settlement blocked: proposal not yet human-confirmed."
        result.final_status = "blocked_no_confirmation"
        return result

    # Load / reuse boundary for replay check
    if boundary is None:
        boundary = load_boundary(mode=mode, results_dir=results_dir)

    # --- Policy gate (full check including human_confirmed=True) ---
    if task is not None:
        policy = run_policy_checks(
            task=task,
            acceptance_passed=proposal.acceptance_passed,
            human_confirmed=True,
            requested_amount=proposal.amount,
            registered_recipient=proposal.registered_recipient,
            requested_recipient=proposal.registered_recipient,
            requested_chain=proposal.chain_id,
            requested_token=proposal.token_id,
            boundary=boundary,
        )
        if not policy.allowed:
            result.error = f"Settlement blocked by policy: {policy.block_reason}"
            result.final_status = "blocked_by_policy"
            return result

    registry = SettlementRegistry(store=store)

    # Replay verification
    replay = run_replay(boundary=boundary)
    result.replay_consistent = replay.overall_consistent

    # Derive tx details — only use real Etherscan URL for REPLAY mode with real hash
    is_replay = (mode == BoundaryMode.REPLAY)
    tx_hash = simulated_tx_hash
    cobo_tx_id = simulated_cobo_tx_id
    if is_replay and boundary.tracking:
        tx_hash = tx_hash or boundary.tracking.transaction_hash
        cobo_tx_id = cobo_tx_id or boundary.tracking.cobo_transaction_id
    if not tx_hash:
        tx_hash = f"0xsimulated-{proposal.task_id}"
    if not cobo_tx_id:
        cobo_tx_id = f"cobo-sim-{proposal.task_id}"

    # Only show real Etherscan URL when using Phase 0 replay evidence
    real_hash = is_replay and boundary.tracking and tx_hash == boundary.tracking.transaction_hash
    if real_hash:
        explorer_url = f"https://sepolia.etherscan.io/tx/{tx_hash}"
    else:
        explorer_url = "[local simulation — not a real on-chain tx]"

    try:
        # Create intent
        intent = registry.create_intent(
            intent_id=f"intent-{proposal.task_id}",
            task_id=proposal.task_id,
            request_id=f"pactbounty-{proposal.task_id}",
            amount=proposal.amount,
            token_id=proposal.token_id,
            chain_id=proposal.chain_id,
            recipient_address=proposal.registered_recipient,
            pact_id=proposal.pact_id or "",
        )
        result.intent = intent

        if simulate_failure:
            intent = registry.mark_failed(proposal.task_id, "Simulated transfer failure.")
            result.final_status = "failed"
        elif simulate_manual_review:
            intent = registry.mark_manual_review(
                proposal.task_id, "Manual review required by policy."
            )
            result.final_status = "manual_review"
        else:
            intent = registry.mark_confirmed(
                proposal.task_id, cobo_tx_id, tx_hash, explorer_url
            )
            result.final_status = "confirmed"
            receipt = intent.to_receipt()
            result.receipt_summary = {
                "receipt_id": receipt.receipt_id,
                "task_id": receipt.task_id,
                "tx_hash": receipt.tx_hash,
                "amount": receipt.amount,
                "token_id": receipt.token_id,
                "chain_id": receipt.chain_id,
                "receipt_status": receipt.receipt_status,
                "explorer_url": explorer_url,
            }

        result.intent = intent

        # Collect audit events
        events = store.load_audit_events(proposal.task_id)
        result.audit_events = [
            {"event_type": e.event_type, "detail": e.detail}
            for e in events
        ]

    except DuplicateSettlementError as e:
        result.error = str(e)
        result.final_status = "duplicate_blocked"
    except SettlementBlockedError as e:
        result.error = str(e)
        result.final_status = "settlement_blocked"
    except Exception as e:
        result.error = str(e)
        result.final_status = "error"

    return result
