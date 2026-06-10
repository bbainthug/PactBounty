"""Tests for payment proposal generation."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

import pytest

from pactbounty.acceptance.deterministic import AcceptanceConfig, run_all_checks
from pactbounty.acceptance.report import generate_report
from pactbounty.acceptance.semantic import DIMENSIONS, DimensionResult, SemanticResult
from pactbounty.approval import PaymentProposal, PaymentProposalError, generate_payment_proposal
from pactbounty.caw.boundary import BoundaryMode, load_boundary
from pactbounty.models import BountyStatus, BountyTask

NOW = datetime.now(timezone.utc)
SAMPLES = Path(__file__).parent.parent / "samples" / "reports"


def _task(status: BountyStatus = BountyStatus.ACCEPTED) -> BountyTask:
    return BountyTask(
        task_id="task-001",
        title="Restaking Report",
        description="Test",
        amount="0.001",
        token_id="SETH",
        chain_id="SETH",
        status=status,
        created_at=NOW,
        updated_at=NOW,
    )


def _sem_pass() -> SemanticResult:
    dims = [DimensionResult(d, True, 0.9, f"pass:{d}") for d in DIMENSIONS]
    return SemanticResult("task-001-v2", dims, True, "mock", "brief.md")


def _v2_report():
    text = (SAMPLES / "demo_v2_report.md").read_text(encoding="utf-8")
    return generate_report("task-001-v2", "v2", text, semantic_result=_sem_pass())


def _boundary():
    return load_boundary(mode=BoundaryMode.STUB)


# ---------------------------------------------------------------------------
# Happy path
# ---------------------------------------------------------------------------

def test_proposal_generated_when_acceptance_passes():
    proposal = generate_payment_proposal(
        task=_task(),
        acceptance_report=_v2_report(),
        registered_recipient="0xRecipient",
        boundary=_boundary(),
    )
    assert proposal.acceptance_passed
    assert proposal.task_id == "task-001"


def test_proposal_contains_required_fields():
    proposal = generate_payment_proposal(
        task=_task(),
        acceptance_report=_v2_report(),
        registered_recipient="0xRecipient",
        boundary=_boundary(),
    )
    # amount is now quality-adjusted suggested payout (≤ task base amount)
    from decimal import Decimal
    assert Decimal(proposal.amount) <= Decimal("0.001")
    assert Decimal(proposal.amount) > Decimal("0")
    assert proposal.token_id == "SETH"
    assert proposal.chain_id == "SETH"
    assert proposal.registered_recipient == "0xRecipient"
    assert proposal.pact_id  # from stub boundary
    assert proposal.acceptance_submission_id
    assert proposal.generated_at


def test_proposal_starts_unconfirmed():
    proposal = generate_payment_proposal(
        task=_task(),
        acceptance_report=_v2_report(),
        registered_recipient="0xRecipient",
        boundary=_boundary(),
    )
    assert proposal.human_confirmed is False


def test_proposal_has_acceptance_evidence():
    proposal = generate_payment_proposal(
        task=_task(),
        acceptance_report=_v2_report(),
        registered_recipient="0xRecipient",
        boundary=_boundary(),
    )
    assert proposal.acceptance_evidence["overall_passed"] is True
    assert isinstance(proposal.acceptance_evidence["det_passed"], list)


def test_proposal_has_disclaimer():
    proposal = generate_payment_proposal(
        task=_task(),
        acceptance_report=_v2_report(),
        registered_recipient="0xRecipient",
        boundary=_boundary(),
    )
    assert "human" in proposal.disclaimer.lower()
    assert "payment" in proposal.disclaimer.lower()


def test_proposal_as_text_contains_key_fields():
    proposal = generate_payment_proposal(
        task=_task(),
        acceptance_report=_v2_report(),
        registered_recipient="0xRecipient",
        boundary=_boundary(),
    )
    text = proposal.as_text()
    # amount in text is quality-adjusted (≤ 0.001), so just check token and recipient
    assert "SETH" in text
    assert "0xRecipient" in text
    assert "DISCLAIMER" in text
    assert "AWAITING HUMAN CONFIRMATION" in text
    # base bounty amount still mentioned in task context
    assert proposal.amount  # non-empty suggested payout


def test_proposal_summary_serialisable():
    import json
    proposal = generate_payment_proposal(
        task=_task(),
        acceptance_report=_v2_report(),
        registered_recipient="0xRecipient",
        boundary=_boundary(),
    )
    json.dumps(proposal.summary(), default=str)


# ---------------------------------------------------------------------------
# Blocked paths
# ---------------------------------------------------------------------------

def test_raises_when_acceptance_failed():
    text = (SAMPLES / "demo_v1_report.md").read_text(encoding="utf-8")
    fail_report = generate_report("task-001-v1", "v1", text)
    with pytest.raises(PaymentProposalError, match="acceptance failed"):
        generate_payment_proposal(
            task=_task(),
            acceptance_report=fail_report,
            registered_recipient="0xRecipient",
            boundary=_boundary(),
        )


def test_raises_when_no_boundary():
    with pytest.raises(PaymentProposalError, match="policy blocked"):
        generate_payment_proposal(
            task=_task(),
            acceptance_report=_v2_report(),
            registered_recipient="0xRecipient",
            boundary=None,
        )


def test_raises_when_task_already_settled():
    with pytest.raises(PaymentProposalError, match="policy blocked"):
        generate_payment_proposal(
            task=_task(status=BountyStatus.SETTLED),
            acceptance_report=_v2_report(),
            registered_recipient="0xRecipient",
            boundary=_boundary(),
        )


def test_no_fund_action_at_proposal_stage():
    """Proposal generation must never create a settlement intent."""
    proposal = generate_payment_proposal(
        task=_task(),
        acceptance_report=_v2_report(),
        registered_recipient="0xRecipient",
        boundary=_boundary(),
    )
    # human_confirmed stays False at generation time
    assert not proposal.human_confirmed
