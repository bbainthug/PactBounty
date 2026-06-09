"""Settlement idempotency and receipt records for PactBounty.

Rules:
- One SettlementIntent per task. Creating a second raises DuplicateSettlementError.
- Once a receipt is CONFIRMED, further settlement is blocked.
- PENDING can be updated (recovery path).
- FAILED routes to manual handling with a reason.
- POLICY_DENIED: captured denial saved, no auto-retry.
- All records written to TaskStore (file-based, no CAW).
- No real CAW calls. No Pact creation. No transfer.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Optional

from .store import DataExistsError, TaskStore
from .models import AuditEvent, SettlementReceipt


class DuplicateSettlementError(Exception):
    """Raised when attempting to create a second settlement intent for the same task."""


class SettlementBlockedError(Exception):
    """Raised when settlement is blocked (e.g., already confirmed)."""


# ---------------------------------------------------------------------------
# SettlementIntent — local record before any real transfer
# ---------------------------------------------------------------------------

@dataclass
class SettlementIntent:
    intent_id: str
    task_id: str
    request_id: str          # idempotency key — sent to CAW as transfer request_id
    amount: str
    token_id: str
    chain_id: str
    recipient_address: str
    pact_id: str
    status: str              # "pending" | "confirmed" | "failed" | "manual_review" | "policy_denied"
    cobo_transaction_id: Optional[str] = None
    transaction_hash: Optional[str] = None
    explorer_url: Optional[str] = None
    failure_reason: Optional[str] = None
    denial_code: Optional[str] = None
    denial_reason: Optional[str] = None
    created_at: Optional[str] = None
    updated_at: Optional[str] = None

    def to_receipt(self, settled_at: Optional[datetime] = None) -> SettlementReceipt:
        """Convert a confirmed intent to a SettlementReceipt for persistence."""
        return SettlementReceipt(
            receipt_id=f"rcpt-{self.intent_id}",
            task_id=self.task_id,
            pact_id=self.pact_id,
            tx_hash=self.transaction_hash,
            amount=self.amount,
            token_id=self.token_id,
            chain_id=self.chain_id,
            receipt_status=self.status,
            settled_at=settled_at or datetime.now(timezone.utc),
        )

    def as_dict(self) -> dict:
        return {k: v for k, v in self.__dict__.items()}


# ---------------------------------------------------------------------------
# In-memory + file-backed settlement registry
# ---------------------------------------------------------------------------

class SettlementRegistry:
    """Manages settlement intents and enforces idempotency.

    Backed by TaskStore for receipts, intents, and audit events.
    Intents are kept in memory (this session) AND persisted to file before any CAW call.
    """

    def __init__(self, store: TaskStore) -> None:
        self._store = store
        self._intents: dict[str, SettlementIntent] = {}  # task_id → intent

    # ── Create ──────────────────────────────────────────────────────────────

    def create_intent(
        self,
        intent_id: str,
        task_id: str,
        request_id: str,
        amount: str,
        token_id: str,
        chain_id: str,
        recipient_address: str,
        pact_id: str,
    ) -> SettlementIntent:
        """Create a new settlement intent and persist it immediately.

        Raises DuplicateSettlementError if one already exists for this task_id
        (in-memory OR persisted as a receipt OR persisted intent in the store).
        """
        # Check in-memory first
        if task_id in self._intents:
            existing = self._intents[task_id]
            raise DuplicateSettlementError(
                f"Settlement intent '{existing.intent_id}' (request_id='{existing.request_id}') "
                f"already exists for task '{task_id}'. "
                "Use the existing request_id to avoid duplicate payment."
            )
        # Check persisted receipt (cross-session idempotency)
        try:
            existing_receipt = self._store.load_settlement_receipt(task_id)
            raise DuplicateSettlementError(
                f"A confirmed settlement receipt already exists for task '{task_id}' "
                f"(tx_hash='{existing_receipt.tx_hash}'). Duplicate payment blocked."
            )
        except Exception as e:
            if isinstance(e, DuplicateSettlementError):
                raise
            pass  # TaskNotFoundError / missing receipt is expected — proceed

        # Check persisted intent (cross-session recovery)
        try:
            saved = self._store.load_settlement_intent(task_id)
            intent = SettlementIntent(**{k: v for k, v in saved.items()})
            self._intents[task_id] = intent
            raise DuplicateSettlementError(
                f"A persisted settlement intent already exists for task '{task_id}' "
                f"(request_id='{intent.request_id}', status='{intent.status}'). "
                "Use recover_intent() to continue or inspect this intent."
            )
        except DuplicateSettlementError:
            raise
        except Exception:
            pass  # no persisted intent — proceed

        now = datetime.now(timezone.utc).isoformat()
        intent = SettlementIntent(
            intent_id=intent_id,
            task_id=task_id,
            request_id=request_id,
            amount=amount,
            token_id=token_id,
            chain_id=chain_id,
            recipient_address=recipient_address,
            pact_id=pact_id,
            status="pending",
            created_at=now,
            updated_at=now,
        )
        self._intents[task_id] = intent
        # Persist before any CAW call — enables recovery on restart
        self._store.save_settlement_intent(task_id, intent.as_dict())
        self._append_audit(task_id, "settlement_intent_created", {
            "intent_id": intent_id,
            "request_id": request_id,
            "amount": amount,
        })
        return intent

    # ── Recovery ────────────────────────────────────────────────────────────

    def recover_intent(self, task_id: str) -> Optional[SettlementIntent]:
        """Load persisted intent from disk (cross-session recovery).

        Returns the intent if found, None if no intent was persisted.
        """
        if task_id in self._intents:
            return self._intents[task_id]
        try:
            saved = self._store.load_settlement_intent(task_id)
            intent = SettlementIntent(**{k: v for k, v in saved.items()})
            self._intents[task_id] = intent
            return intent
        except Exception:
            return None

    # ── Update ───────────────────────────────────────────────────────────────

    def mark_confirmed(
        self,
        task_id: str,
        cobo_transaction_id: str,
        transaction_hash: str,
        explorer_url: Optional[str] = None,
    ) -> SettlementIntent:
        """Mark intent as confirmed, persist receipt."""
        intent = self._get(task_id)
        if intent.status == "confirmed":
            raise SettlementBlockedError(
                f"Task '{task_id}' is already confirmed (hash={intent.transaction_hash}). "
                "Duplicate settlement blocked."
            )
        intent.status = "confirmed"
        intent.cobo_transaction_id = cobo_transaction_id
        intent.transaction_hash = transaction_hash
        intent.explorer_url = explorer_url
        intent.updated_at = datetime.now(timezone.utc).isoformat()

        self._store.save_settlement_intent(task_id, intent.as_dict())

        receipt = intent.to_receipt()
        try:
            self._store.save_settlement_receipt(receipt)
        except DataExistsError:
            pass  # already saved — idempotent

        self._append_audit(task_id, "settlement_confirmed", {
            "cobo_transaction_id": cobo_transaction_id,
            "transaction_hash": transaction_hash,
        })
        return intent

    def mark_failed(self, task_id: str, reason: str) -> SettlementIntent:
        """Mark intent as failed, route to manual review."""
        intent = self._get(task_id)
        if intent.status == "confirmed":
            raise SettlementBlockedError(
                f"Cannot mark confirmed settlement as failed for task '{task_id}'."
            )
        intent.status = "failed"
        intent.failure_reason = reason
        intent.updated_at = datetime.now(timezone.utc).isoformat()
        self._store.save_settlement_intent(task_id, intent.as_dict())
        self._append_audit(task_id, "settlement_failed", {"reason": reason})
        return intent

    def mark_manual_review(self, task_id: str, reason: str) -> SettlementIntent:
        """Route to manual review."""
        intent = self._get(task_id)
        intent.status = "manual_review"
        intent.failure_reason = reason
        intent.updated_at = datetime.now(timezone.utc).isoformat()
        self._store.save_settlement_intent(task_id, intent.as_dict())
        self._append_audit(task_id, "settlement_manual_review", {"reason": reason})
        return intent

    def mark_policy_denied(
        self,
        task_id: str,
        denial_code: Optional[str],
        denial_reason: Optional[str],
    ) -> SettlementIntent:
        """Record CAW policy denial. No auto-retry. Requires manual handling."""
        intent = self._get(task_id)
        intent.status = "policy_denied"
        intent.denial_code = denial_code
        intent.denial_reason = denial_reason
        intent.updated_at = datetime.now(timezone.utc).isoformat()
        self._store.save_settlement_intent(task_id, intent.as_dict())
        self._append_audit(task_id, "settlement_policy_denied", {
            "denial_code": denial_code,
            "denial_reason": (denial_reason or "")[:200],
            "no_auto_retry": True,
        })
        return intent

    def recover_pending(self, task_id: str) -> SettlementIntent:
        """Return the pending intent for recovery (e.g., poll again)."""
        intent = self._get(task_id)
        if intent.status != "pending":
            raise SettlementBlockedError(
                f"Task '{task_id}' intent status='{intent.status}' — only 'pending' can be recovered."
            )
        return intent

    # ── Query ────────────────────────────────────────────────────────────────

    def get_intent(self, task_id: str) -> Optional[SettlementIntent]:
        return self._intents.get(task_id)

    def is_confirmed(self, task_id: str) -> bool:
        intent = self._intents.get(task_id)
        return intent is not None and intent.status == "confirmed"

    def is_pending(self, task_id: str) -> bool:
        intent = self._intents.get(task_id)
        return intent is not None and intent.status == "pending"

    # ── Helpers ──────────────────────────────────────────────────────────────

    def _get(self, task_id: str) -> SettlementIntent:
        intent = self._intents.get(task_id)
        if intent is None:
            raise KeyError(f"No settlement intent found for task '{task_id}'.")
        return intent

    def _append_audit(self, task_id: str, event_type: str, detail: dict) -> None:
        event = AuditEvent(
            event_id=f"audit-{event_type}-{task_id}",
            task_id=task_id,
            event_type=event_type,
            actor="system",
            detail=detail,
            occurred_at=datetime.now(timezone.utc),
        )
        try:
            self._store.append_audit_event(event)
        except Exception:
            pass  # audit failure must never block settlement logic
