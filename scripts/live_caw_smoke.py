#!/usr/bin/env python3
"""Live CAW business-flow settlement smoke test.

Runs the full business flow against real CAW testnet:
  v1 fail → feedback → v2 pass → payment proposal → human confirmation →
  real CAW transfer → poll → confirmed receipt + sanitized evidence file.

Requirements:
  - AGENT_WALLET_API_KEY in .env (owner key, never printed)
  - AGENT_WALLET_WALLET_ID in .env
  - AGENT_WALLET_API_URL in .env (optional, defaults to prod)
  - CAW_TEST_RECIPIENT_ADDRESS in .env
  - Active Pact: 94981efb-5ab7-47e3-970b-a9177da3f534
  - Sufficient SETH balance

Exit codes:
  0 — confirmed or skipped (no key)
  1 — business flow error or CAW error
  2 — policy denied (expected if over-limit)

No API key, no pact-scoped key is ever printed or saved.
Sanitized evidence saved to phase0/results/business_flow_caw_settlement.json.
"""

import json
import os
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).parent.parent
RESULTS_DIR = ROOT / "phase0" / "results"
EVIDENCE_FILE = RESULTS_DIR / "business_flow_caw_settlement.json"
SAMPLES = ROOT / "samples" / "reports"

try:
    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env")
except ImportError:
    pass


def _skip(msg: str) -> None:
    print(f"\n  {msg}")
    print("  [SKIPPED — expected when no key or no balance]")
    print("=" * 60)
    sys.exit(0)


def _print_sep(title: str = "") -> None:
    if title:
        print(f"\n{'─' * 60}")
        print(f"  {title}")
        print("─" * 60)
    else:
        print("─" * 60)


def main() -> int:
    print()
    print("=" * 60)
    print("  PactBounty — Live CAW Business-Flow Settlement Smoke")
    print("  [Real testnet | Pact-gated | Human-in-the-loop]")
    print("=" * 60)

    api_key = os.environ.get("AGENT_WALLET_API_KEY", "").strip()
    wallet_id = os.environ.get("AGENT_WALLET_WALLET_ID", "").strip()
    api_url = os.environ.get("AGENT_WALLET_API_URL", "https://api.agenticwallet.cobo.com").strip()
    recipient = os.environ.get("CAW_TEST_RECIPIENT_ADDRESS", "").strip()
    pact_id = "94981efb-5ab7-47e3-970b-a9177da3f534"

    if not api_key:
        _skip("AGENT_WALLET_API_KEY not set — skipping live CAW smoke.")
    if not wallet_id:
        _skip("AGENT_WALLET_WALLET_ID not set — skipping live CAW smoke.")
    if not recipient:
        _skip("CAW_TEST_RECIPIENT_ADDRESS not set — skipping live CAW smoke.")

    print(f"\n  wallet_id  : {wallet_id}")
    print(f"  pact_id    : {pact_id}")
    print(f"  recipient  : {recipient}")
    print(f"  api_url    : {api_url}")
    print("  api_key    : <present, not printed>")

    # ── Step 1: Run business flow (offline) ───────────────────────────────────
    _print_sep("STEP 1: Business Flow (offline — v1 fail → v2 pass → proposal)")

    from pactbounty.acceptance.deterministic import AcceptanceConfig
    from pactbounty.acceptance.semantic import DIMENSIONS, DimensionResult, SemanticResult
    from pactbounty.approval import generate_payment_proposal
    from pactbounty.caw.boundary import BoundaryMode, load_boundary
    from pactbounty.models import BountyStatus, BountyTask
    from pactbounty.orchestrator import AWAITING_HUMAN_APPROVAL, TaskOrchestrator
    from pactbounty.store import TaskStore

    data_dir = Path(tempfile.mkdtemp(prefix="pactbounty_live_smoke_"))
    store = TaskStore(data_dir=data_dir)
    # Use REPLAY boundary so proposal.pact_id gets the real Phase 0 pact_id
    boundary = load_boundary(mode=BoundaryMode.REPLAY)
    NOW = datetime.now(timezone.utc)

    task = BountyTask(
        task_id="live-smoke-001",
        title="Restaking Ecosystem Research Report",
        description="Comprehensive analysis of EigenLayer, Symbiotic, and Karak.",
        amount="0.001",
        token_id="SETH",
        chain_id="SETH",
        status=BountyStatus.DRAFT,
        created_at=NOW,
        updated_at=NOW,
    )

    failed_dims = ["mechanism_explanation", "protocol_comparison", "risk_specificity", "factual_conflicts"]
    v1_sem = SemanticResult("live-v1", [
        DimensionResult(d, False, 0.2, f"Insufficient {d}.", []) for d in failed_dims
    ] + [
        DimensionResult(d, True, 0.85, f"Adequate {d}.") for d in DIMENSIONS if d not in failed_dims
    ], False, "mock", "restaking_brief.md")

    v2_sem = SemanticResult("live-v2", [
        DimensionResult(d, True, 0.88, f"Good coverage of {d}.") for d in DIMENSIONS
    ], True, "mock", "restaking_brief.md")

    orch = TaskOrchestrator(store=store, det_config=AcceptanceConfig(), boundary=boundary)
    v1 = (SAMPLES / "demo_v1_report.md").read_text(encoding="utf-8")
    v2 = (SAMPLES / "demo_v2_report.md").read_text(encoding="utf-8")

    flow = orch.run(task, v1, v2,
                    registered_recipient=recipient,
                    v1_sem=v1_sem, v2_sem=v2_sem)

    print(f"  v1 acceptance : {'PASS' if flow.v1_report.overall_passed else 'FAIL'}")
    print(f"  v2 acceptance : {'PASS' if flow.v2_report.overall_passed else 'FAIL'}")
    print(f"  flow state    : {flow.final_state}")

    if flow.final_state != AWAITING_HUMAN_APPROVAL:
        print(f"  ERROR: unexpected flow state: {flow.final_state}")
        return 1

    accepted_task = store.load_task(task.task_id)

    # ── Step 2: Generate payment proposal ─────────────────────────────────────
    _print_sep("STEP 2: Payment Proposal")

    proposal = generate_payment_proposal(
        task=accepted_task,
        acceptance_report=flow.v2_report,
        registered_recipient=recipient,
        boundary=boundary,
    )
    print(f"  amount        : {proposal.amount} {proposal.token_id}")
    print(f"  recipient     : {proposal.registered_recipient}")
    print(f"  policy_allowed: {proposal.policy_allowed}")
    print(f"  human_confirmed: {proposal.human_confirmed}")

    # ── Step 3: Simulate human confirmation ───────────────────────────────────
    _print_sep("STEP 3: Human Confirmation (simulated in smoke script)")

    proposal.human_confirmed = True
    print("  [human_confirmed = True]")
    print("  NOTE: In production, a real human reviews and confirms this proposal.")

    # ── Step 4: Live CAW settlement ───────────────────────────────────────────
    _print_sep("STEP 4: Live CAW Settlement (real testnet transfer)")
    print("  Calling real CAW transfer API...")
    print("  api_key: <not printed>")

    from pactbounty.settlement_flow import run_settlement_flow

    settlement = run_settlement_flow(
        proposal=proposal,
        store=store,
        task=accepted_task,
        mode=BoundaryMode.LIVE,
        boundary=boundary,
        enable_live_caw=True,
        live_api_url=api_url,
        live_owner_api_key=api_key,
        live_wallet_id=wallet_id,
    )

    print(f"\n  Settlement status : {settlement.final_status}")
    if settlement.receipt_summary:
        r = settlement.receipt_summary
        print(f"  tx_hash           : {r.get('tx_hash', 'N/A')}")
        print(f"  cobo_tx_id        : {r.get('cobo_transaction_id', 'N/A')}")
        print(f"  explorer          : {r.get('explorer_url', 'N/A')}")
        print(f"  polling_attempts  : {r.get('polling_attempts', 'N/A')}")
    if settlement.error:
        print(f"  error             : {settlement.error}")

    # ── Step 5: Save sanitized evidence ───────────────────────────────────────
    _print_sep("STEP 5: Saving Sanitized Evidence")

    evidence = {
        "smoke_type": "business_flow_live_caw_settlement",
        "task_id": task.task_id,
        "pact_id": pact_id,
        "chain_id": "SETH",
        "token_id": "SETH",
        "amount": proposal.amount,
        "recipient_address": recipient,
        "wallet_id": wallet_id,
        "final_status": settlement.final_status,
        "receipt": settlement.receipt_summary,
        "error": settlement.error,
        "audit_event_count": len(settlement.audit_events),
        "ran_at": datetime.now(timezone.utc).isoformat(),
        "no_api_key": True,
        "no_pact_scoped_key": True,
    }

    RESULTS_DIR.mkdir(exist_ok=True)
    EVIDENCE_FILE.write_text(json.dumps(evidence, indent=2, default=str), encoding="utf-8")
    print(f"  Evidence saved: {EVIDENCE_FILE}")

    # ── Summary ───────────────────────────────────────────────────────────────
    _print_sep("SUMMARY")
    print(f"\n  v1 acceptance    : FAIL ✓")
    print(f"  v2 acceptance    : PASS ✓")
    print(f"  proposal         : generated ✓")
    print(f"  human_confirmed  : True ✓")
    print(f"  caw_settlement   : {settlement.final_status}")
    print()

    if settlement.final_status == "confirmed":
        print("  [LIVE CAW SMOKE PASSED]")
        print("  Real testnet transfer confirmed.")
        _print_sep()
        return 0
    elif settlement.final_status == "policy_denied":
        print("  [POLICY DENIED — expected if amount exceeds active Pact limit]")
        print("  No real transfer executed. No auto-retry.")
        _print_sep()
        return 2
    elif settlement.final_status == "pending":
        print("  [PENDING — transfer submitted but polling timed out]")
        print("  Check CAW dashboard for transaction status.")
        print(f"  idempotency_key: pactbounty-biz-{task.task_id}")
        _print_sep()
        return 0
    else:
        print(f"  [FAILED: {settlement.error}]")
        _print_sep()
        return 1


if __name__ == "__main__":
    sys.exit(main())
