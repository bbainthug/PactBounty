"""Settlement flow — connects human confirmation to settlement registry.

Three paths:
  STUB/REPLAY (default, offline):
    Creates local simulated receipt. No real CAW calls. No transfer.

  LIVE (explicit opt-in only):
    Calls real CAW transfer via live_adapter. Requires human_confirmed=True
    AND enable_live_caw=True. All pre-conditions re-verified before call.
    Policy denial → policy_denied status, no auto-retry.

No new Pact. No Streamlit. API key never printed.
"""

from __future__ import annotations

import asyncio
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
    # Live CAW opt-in — must be explicitly set True; ignored in STUB/REPLAY
    enable_live_caw: bool = False,
    live_api_url: Optional[str] = None,
    live_owner_api_key: Optional[str] = None,  # never printed/saved
    live_wallet_id: Optional[str] = None,
) -> FlowSettlementResult:
    """Run settlement after human confirmation.

    STUB/REPLAY: local simulation, no network. Default path.
    LIVE: real CAW transfer. Requires enable_live_caw=True AND human_confirmed=True.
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

    # Route to live or simulated path
    if enable_live_caw and mode == BoundaryMode.LIVE:
        return _run_live_settlement(
            proposal=proposal,
            task=task,
            registry=registry,
            store=store,
            result=result,
            api_url=live_api_url or "",
            owner_api_key=live_owner_api_key or "",
            wallet_id=live_wallet_id or "",
            boundary=boundary,
        )
    else:
        return _run_simulated_settlement(
            proposal=proposal,
            registry=registry,
            store=store,
            result=result,
            mode=mode,
            boundary=boundary,
            simulated_tx_hash=simulated_tx_hash,
            simulated_cobo_tx_id=simulated_cobo_tx_id,
            simulate_failure=simulate_failure,
            simulate_manual_review=simulate_manual_review,
        )


# ---------------------------------------------------------------------------
# Simulated path (STUB / REPLAY)
# ---------------------------------------------------------------------------

def _run_simulated_settlement(
    proposal: PaymentProposal,
    registry: SettlementRegistry,
    store: TaskStore,
    result: FlowSettlementResult,
    mode: BoundaryMode,
    boundary: CAWBoundarySummary,
    simulated_tx_hash: Optional[str],
    simulated_cobo_tx_id: Optional[str],
    simulate_failure: bool,
    simulate_manual_review: bool,
) -> FlowSettlementResult:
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

    real_hash = is_replay and boundary.tracking and tx_hash == boundary.tracking.transaction_hash
    explorer_url = (
        f"https://sepolia.etherscan.io/tx/{tx_hash}"
        if real_hash
        else "[local simulation — not a real on-chain tx]"
    )

    try:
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
        result.audit_events = [
            {"event_type": e.event_type, "detail": e.detail}
            for e in store.load_audit_events(proposal.task_id)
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


# ---------------------------------------------------------------------------
# Live path (real CAW transfer)
# ---------------------------------------------------------------------------

def _run_live_settlement(
    proposal: PaymentProposal,
    task: Optional[BountyTask],
    registry: SettlementRegistry,
    store: TaskStore,
    result: FlowSettlementResult,
    api_url: str,
    owner_api_key: str,   # never printed/saved
    wallet_id: str,
    boundary: CAWBoundarySummary,
) -> FlowSettlementResult:
    from .caw.live_adapter import (
        LiveCAWError,
        LiveCAWPolicyDenied,
        execute_live_transfer,
        query_live_transfer_status,
    )

    if not owner_api_key:
        result.error = "Live CAW settlement requires owner_api_key."
        result.final_status = "error"
        return result

    # Idempotency key = deterministic from task_id, persisted before CAW call
    idempotency_key = f"pactbounty-biz-{proposal.task_id}"

    # Check for existing intent (cross-session recovery)
    existing = registry.recover_intent(proposal.task_id)
    if existing is not None:
        if existing.status == "confirmed":
            result.error = f"Already confirmed (tx={existing.transaction_hash}). Duplicate blocked."
            result.final_status = "duplicate_blocked"
            return result
        if existing.status == "policy_denied":
            result.error = (
                f"Previous attempt was policy-denied "
                f"(code={existing.denial_code}). No auto-retry."
            )
            result.final_status = "policy_denied"
            return result
        if existing.status in ("failed", "manual_review"):
            result.error = (
                f"Previous attempt status='{existing.status}' "
                f"({existing.failure_reason}). No auto-retry."
            )
            result.final_status = existing.status
            return result
        # status == "pending" → query-only, do NOT call transfer_tokens again
        idempotency_key = existing.request_id
        result.intent = existing
        try:
            live_result = asyncio.run(query_live_transfer_status(
                api_url=api_url,
                owner_api_key=owner_api_key,
                wallet_id=wallet_id,
                idempotency_key=idempotency_key,
            ))
        except LiveCAWError as e:
            result.error = str(e)
            result.final_status = "failed"
            return result
        return _apply_live_result(live_result, existing, registry, store, proposal, result)
    else:
        # Create and persist intent BEFORE any CAW call
        try:
            intent = registry.create_intent(
                intent_id=f"intent-live-{proposal.task_id}",
                task_id=proposal.task_id,
                request_id=idempotency_key,
                amount=proposal.amount,
                token_id=proposal.token_id,
                chain_id=proposal.chain_id,
                recipient_address=proposal.registered_recipient,
                pact_id=proposal.pact_id or (boundary.pact.pact_id if boundary.pact else ""),
            )
            result.intent = intent
        except DuplicateSettlementError as e:
            result.error = str(e)
            result.final_status = "duplicate_blocked"
            return result

    # Execute live transfer (only reached when no existing intent)
    try:
        live_result = asyncio.run(execute_live_transfer(
            api_url=api_url,
            owner_api_key=owner_api_key,
            wallet_id=wallet_id,
            pact_id=proposal.pact_id or (boundary.pact.pact_id if boundary.pact else ""),
            idempotency_key=idempotency_key,
            amount=proposal.amount,
            token_id=proposal.token_id,
            chain_id=proposal.chain_id,
            recipient_address=proposal.registered_recipient,
            description=f"PactBounty settlement task={proposal.task_id}",
        ))

    except LiveCAWPolicyDenied as e:
        intent = registry.mark_policy_denied(proposal.task_id, e.code, e.reason)
        result.intent = intent
        result.error = f"CAW policy denied: code={e.code} reason={e.reason}"
        result.final_status = "policy_denied"
        result.audit_events = [
            {"event_type": ev.event_type, "detail": ev.detail}
            for ev in store.load_audit_events(proposal.task_id)
        ]
        return result

    except LiveCAWError as e:
        intent = registry.mark_failed(proposal.task_id, str(e))
        result.intent = intent
        result.error = str(e)
        result.final_status = "failed"
        result.audit_events = [
            {"event_type": ev.event_type, "detail": ev.detail}
            for ev in store.load_audit_events(proposal.task_id)
        ]
        return result

    intent = registry.get_intent(proposal.task_id) or result.intent
    return _apply_live_result(live_result, intent, registry, store, proposal, result)


def _apply_live_result(
    live_result,
    intent,
    registry: SettlementRegistry,
    store: TaskStore,
    proposal,
    result: FlowSettlementResult,
) -> FlowSettlementResult:
    """Map a LiveTransferResult onto the registry and FlowSettlementResult."""
    if live_result.status == "confirmed":
        explorer_url = live_result.explorer_url or f"https://sepolia.etherscan.io/tx/{live_result.transaction_hash}"
        if intent.status != "confirmed":
            intent = registry.mark_confirmed(
                proposal.task_id,
                live_result.cobo_transaction_id or "",
                live_result.transaction_hash or "",
                explorer_url,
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
            "cobo_transaction_id": live_result.cobo_transaction_id,
            "polling_attempts": live_result.polling_attempts,
        }
    elif live_result.status == "pending":
        result.final_status = "pending"
        result.error = live_result.failure_reason
    else:
        if intent.status not in ("confirmed", "failed", "policy_denied"):
            intent = registry.mark_failed(proposal.task_id, live_result.failure_reason or "unknown")
        result.final_status = "failed"
        result.error = live_result.failure_reason

    result.intent = intent
    result.audit_events = [
        {"event_type": ev.event_type, "detail": ev.detail}
        for ev in store.load_audit_events(proposal.task_id)
    ]
    return result
