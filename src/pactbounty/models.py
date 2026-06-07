"""Core data contracts for PactBounty.

Rules enforced here:
- Amount fields are decimal strings, never float.
- BountyStatus transitions are declared in ALLOWED_TRANSITIONS.
- Required string fields (task_id, title) must not be empty.
"""

from datetime import datetime
from decimal import Decimal, InvalidOperation
from enum import Enum
from typing import Optional

from pydantic import BaseModel, field_validator


def _validate_amount(v) -> str:
    """Accept decimal strings; reject float inputs and invalid values."""
    if isinstance(v, float):
        raise ValueError(
            "amount must be a decimal string, not float — use '0.001' not 0.001"
        )
    try:
        d = Decimal(str(v))
    except InvalidOperation:
        raise ValueError(f"'{v}' is not a valid decimal string")
    if d < 0:
        raise ValueError("amount must be non-negative")
    return str(d)


class BountyStatus(str, Enum):
    DRAFT = "draft"
    OPEN = "open"
    IN_REVIEW = "in_review"
    ACCEPTED = "accepted"
    SETTLED = "settled"
    CANCELLED = "cancelled"


ALLOWED_TRANSITIONS: dict[BountyStatus, set] = {
    BountyStatus.DRAFT:     {BountyStatus.OPEN, BountyStatus.CANCELLED},
    BountyStatus.OPEN:      {BountyStatus.IN_REVIEW, BountyStatus.CANCELLED},
    BountyStatus.IN_REVIEW: {BountyStatus.ACCEPTED, BountyStatus.OPEN, BountyStatus.CANCELLED},
    BountyStatus.ACCEPTED:  {BountyStatus.SETTLED, BountyStatus.CANCELLED},
    BountyStatus.SETTLED:   set(),
    BountyStatus.CANCELLED: set(),
}


class AcceptanceVerdict(str, Enum):
    PENDING = "pending"
    ACCEPTED = "accepted"
    REJECTED = "rejected"
    NEEDS_REVISION = "needs_revision"


class AcceptanceCriteria(BaseModel):
    criterion_id: str
    description: str
    required: bool = True


class BountyTask(BaseModel):
    task_id: str
    title: str
    description: str
    amount: str
    token_id: str
    chain_id: str
    status: BountyStatus = BountyStatus.DRAFT
    criteria: list[AcceptanceCriteria] = []
    created_at: datetime
    updated_at: datetime

    @field_validator("amount", mode="before")
    @classmethod
    def amount_must_be_decimal_string(cls, v) -> str:
        return _validate_amount(v)

    @field_validator("task_id", "title", mode="before")
    @classmethod
    def must_not_be_empty(cls, v) -> str:
        if not str(v).strip():
            raise ValueError("field must not be empty")
        return v


class Submission(BaseModel):
    submission_id: str
    task_id: str
    version: int
    submitter: str
    content: str
    submitted_at: datetime

    @field_validator("version")
    @classmethod
    def version_must_be_positive(cls, v) -> int:
        if v < 1:
            raise ValueError("version must be >= 1")
        return v


class AcceptanceResult(BaseModel):
    result_id: str
    task_id: str
    submission_id: str
    verdict: AcceptanceVerdict
    rationale: str
    evaluated_at: datetime


class PactSummary(BaseModel):
    pact_id: str
    task_id: str
    wallet_id: str
    amount_limit: str
    chain_id: str
    token_id: str
    pact_status: str
    created_at: datetime

    @field_validator("amount_limit", mode="before")
    @classmethod
    def amount_limit_must_be_decimal_string(cls, v) -> str:
        return _validate_amount(v)


class PolicyCheckSummary(BaseModel):
    check_id: str
    task_id: str
    pact_id: str
    amount_requested: str
    allowed: bool
    denial_code: Optional[str] = None
    checked_at: datetime

    @field_validator("amount_requested", mode="before")
    @classmethod
    def amount_requested_must_be_decimal_string(cls, v) -> str:
        return _validate_amount(v)


class SettlementReceipt(BaseModel):
    receipt_id: str
    task_id: str
    pact_id: str
    tx_hash: Optional[str] = None
    amount: str
    token_id: str
    chain_id: str
    receipt_status: str
    settled_at: datetime

    @field_validator("amount", mode="before")
    @classmethod
    def amount_must_be_decimal_string(cls, v) -> str:
        return _validate_amount(v)


class AuditEvent(BaseModel):
    event_id: str
    task_id: str
    event_type: str
    actor: str
    detail: dict = {}
    occurred_at: datetime
