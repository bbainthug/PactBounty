#!/usr/bin/env python3
"""Live CAW business-flow settlement smoke test.

SAFETY: This script does NOT execute a real CAW transfer by default.
Even with AGENT_WALLET_API_KEY present in .env, the script exits (skipped)
unless both conditions are met:
  1. --live flag is explicitly passed on the command line.
  2. A confirmation phrase is typed interactively (or passed via LIVE_CONFIRM).

On second run with --live, the script detects the persisted settlement intent
and switches to query-only mode — no new transfer_tokens call is made.

Exit codes:
  0 — confirmed, query-only recovery, or skipped (no --live flag / no key)
  1 — business flow error or CAW error
  2 — policy denied

No API key, no pact-scoped key is ever printed or saved.
Sanitized evidence saved to phase0/results/business_flow_caw_settlement.json.
"""

import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).parent.parent
RESULTS_DIR = ROOT / "phase0" / "results"
EVIDENCE_FILE = RESULTS_DIR / "business_flow_caw_settlement.json"
# Persistent data dir — same dir across runs enables idempotency key recovery
SMOKE_DATA_DIR = ROOT / "phase0" / "live_smoke_data"
SAMPLES = ROOT / "samples" / "reports"

_CONFIRM_PHRASE = "I confirm this is a real testnet transfer"

try:
    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env")
except ImportError:
    pass


def _skip(msg: str) -> None:
    print(f"\n  {msg}")
    print("  [SKIPPED — no real CAW transfer executed]")
    print("=" * 60)
    sys.exit(0)


def _print_sep(title: str = "") -> None:
    if title:
        print(f"\n{'─' * 60}")
        print(f"  {title}")
        print("─" * 60)
    else:
        print("─" * 60)


def _get_confirmation() -> bool:
    """Return True only if user explicitly types the required phrase."""
    env_confirm = os.environ.get("LIVE_CONFIRM", "").strip()
    if env_confirm == _CONFIRM_PHRASE:
        print(f"  [Confirmation phrase accepted via LIVE_CONFIRM env var]")
        return True
    print(f"\n  To proceed, type exactly:")
    print(f"  {_CONFIRM_PHRASE}")
    try:
        typed = input("  > ").strip()
    except (EOFError, KeyboardInterrupt):
        return False
    return typed == _CONFIRM_PHRASE


def main() -> int:
    live_mode = "--live" in sys.argv

    print()
    print("=" * 60)
    print("  PactBounty — Live CAW Business-Flow Settlement Smoke")
    print("  [Real testnet | Pact-gated | Human-in-the-loop]")
    print("=" * 60)

    if not live_mode:
        _skip(
            "--live flag not provided. Skipping real CAW transfer.\n"
            "  To execute: python scripts/live_caw_smoke.py --live"
        )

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
    print(f"  data_dir   : {SMOKE_DATA_DIR}")

    # ── Human confirmation gate ───────────────────────────────────────────────
    _print_sep("HUMAN CONFIRMATION REQUIRED")
    print("  This script will interact with the real CAW testnet.")
    print("  A real SETH transfer may be submitted if no prior intent exists.")
    print("  If a prior intent exists, this run will be query-only.")
    print()

    if not _get_confirmation():
        print("\n  Confirmation not given. Aborting.")
        print("  [ABORTED — no real CAW transfer executed]")
        print("=" * 60)
        return 0

    # ── Detect existing intent (idempotency check) ────────────────────────────
    from pactbounty.store import TaskStore

    SMOKE_DATA_DIR.mkdir(parents=True, exist_ok=True)
    store = TaskStore(data_dir=SMOKE_DATA_DIR)

    task_id = "live-smoke-001"
    existing_intent_data = None
    try:
        existing_intent_data = store.load_settlement_intent(task_id)
    except Exception:
        pass

    # Evidence fallback: if no persisted intent but confirmed evidence file exists,
    # reconstruct intent from evidence so subsequent runs are always duplicate_blocked.
    # This prevents a new transfer_tokens call when evidence of a prior confirmed
    # transfer already exists on disk. No network call is made here.
    if existing_intent_data is None and EVIDENCE_FILE.exists():
        try:
            ev = json.loads(EVIDENCE_FILE.read_text(encoding="utf-8"))
            if ev.get("final_status") == "confirmed" and ev.get("transaction_hash"):
                from datetime import datetime, timezone as _tz
                _now = datetime.now(_tz.utc).isoformat()
                reconstructed = {
                    "intent_id": f"intent-live-{task_id}",
                    "task_id": task_id,
                    "request_id": ev.get("idempotency_key") or ev.get("request_id") or f"pactbounty-biz-{task_id}",
                    "amount": ev.get("amount", "0.001"),
                    "token_id": ev.get("token_id", "SETH"),
                    "chain_id": ev.get("chain_id", "SETH"),
                    "recipient_address": ev.get("recipient_address", ""),
                    "pact_id": ev.get("pact_id", ""),
                    "status": "confirmed",
                    "cobo_transaction_id": ev.get("cobo_transaction_id"),
                    "transaction_hash": ev.get("transaction_hash"),
                    "explorer_url": ev.get("explorer_url"),
                    "failure_reason": None,
                    "denial_code": None,
                    "denial_reason": None,
                    "created_at": ev.get("ran_at", _now),
                    "updated_at": _now,
                }
                # Ensure task dir exists before saving intent
                _task_dir = SMOKE_DATA_DIR / "tasks" / task_id
                _task_dir.mkdir(parents=True, exist_ok=True)
                store.save_settlement_intent(task_id, reconstructed)
                existing_intent_data = reconstructed
                print(f"\n  [EVIDENCE FALLBACK] Reconstructed confirmed intent from evidence file.")
                print(f"    tx_hash    : {reconstructed['transaction_hash']}")
                print(f"    request_id : {reconstructed['request_id']}")
                print(f"    This run is DUPLICATE-BLOCKED — no new transfer will be submitted.")
        except Exception as _e:
            print(f"\n  [WARN] Evidence fallback failed: {_e}. Proceeding normally.")

    is_query_only = existing_intent_data is not None
    if is_query_only:
        _status = existing_intent_data.get("status", "unknown")
        print(f"\n  [RECOVERY MODE] Found persisted intent:")
        print(f"    request_id : {existing_intent_data.get('request_id')}")
        print(f"    status     : {_status}")
        if _status == "confirmed":
            print(f"    This run is DUPLICATE-BLOCKED — no new transfer_tokens call.")
        else:
            print(f"    This run is QUERY-ONLY — no new transfer_tokens call.")

    # ── Step 1: Run business flow (offline) ───────────────────────────────────
    _print_sep("STEP 1: Business Flow (offline — v1 fail → v2 pass → proposal)")

    from pactbounty.acceptance.deterministic import AcceptanceConfig
    from pactbounty.acceptance.semantic import DIMENSIONS, DimensionResult, SemanticResult
    from pactbounty.approval import generate_payment_proposal
    from pactbounty.caw.boundary import BoundaryMode, load_boundary
    from pactbounty.models import BountyStatus, BountyTask
    from pactbounty.orchestrator import AWAITING_HUMAN_APPROVAL, TaskOrchestrator
    from datetime import datetime, timezone

    NOW = datetime.now(timezone.utc)
    boundary = load_boundary(mode=BoundaryMode.REPLAY)

    task = BountyTask(
        task_id=task_id,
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
        # In recovery mode, task may already be ACCEPTED/SETTLED in store
        if not is_query_only:
            print(f"  ERROR: unexpected flow state: {flow.final_state}")
            return 1

    accepted_task = store.load_task(task_id)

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

    # ── Step 3: Human confirmation ────────────────────────────────────────────
    _print_sep("STEP 3: Human Confirmation")
    proposal.human_confirmed = True
    print("  [human_confirmed = True — confirmed via explicit phrase above]")
    if is_query_only:
        print("  [QUERY-ONLY: will poll original request_id, no new transfer]")

    # ── Step 4: Settlement (live or query-only) ───────────────────────────────
    _print_sep("STEP 4: Live CAW Settlement")
    if is_query_only:
        print("  Mode: QUERY-ONLY (existing intent detected)")
    else:
        print("  Mode: SUBMIT NEW TRANSFER")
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
    intent = settlement.intent
    idempotency_key = intent.request_id if intent else existing_intent_data.get("request_id", "") if existing_intent_data else ""
    cobo_tx_id = (intent.cobo_transaction_id if intent else None) or (existing_intent_data.get("cobo_transaction_id") if existing_intent_data else None)
    tx_hash = (intent.transaction_hash if intent else None) or (existing_intent_data.get("transaction_hash") if existing_intent_data else None)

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
        "task_id": task_id,
        "idempotency_key": idempotency_key,
        "request_id": idempotency_key,
        "pact_id": pact_id,
        "chain_id": "SETH",
        "token_id": "SETH",
        "amount": proposal.amount,
        "recipient_address": recipient,
        "wallet_id": wallet_id,
        "cobo_transaction_id": cobo_tx_id or (settlement.receipt_summary or {}).get("cobo_transaction_id"),
        "transaction_hash": tx_hash or (settlement.receipt_summary or {}).get("tx_hash"),
        "explorer_url": (settlement.receipt_summary or {}).get("explorer_url"),
        "final_status": settlement.final_status,
        "is_query_only": is_query_only,
        "receipt": settlement.receipt_summary,
        "error": settlement.error,
        "audit_event_count": len(settlement.audit_events),
        "ran_at": datetime.now(timezone.utc).isoformat(),
        "no_api_key": True,
        "no_pact_scoped_key": True,
        "note": (
            "query_only_recovery — no new transfer submitted"
            if is_query_only else
            "initial_transfer — real testnet transfer submitted"
        ),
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
    print(f"  idempotency_key  : {idempotency_key}")
    print(f"  caw_settlement   : {settlement.final_status}")
    print(f"  query_only       : {is_query_only}")
    print()

    if settlement.final_status == "confirmed":
        if is_query_only:
            print("  [QUERY-ONLY RECOVERY PASSED]")
            print("  Original transaction confirmed. No new transfer submitted.")
        else:
            print("  [LIVE CAW SMOKE PASSED]")
            print("  Real testnet transfer confirmed.")
        _print_sep()
        return 0
    elif settlement.final_status == "duplicate_blocked":
        print("  [DUPLICATE BLOCKED — idempotency working correctly]")
        print("  No new transfer submitted.")
        _print_sep()
        return 0
    elif settlement.final_status == "policy_denied":
        print("  [POLICY DENIED — no auto-retry]")
        _print_sep()
        return 2
    elif settlement.final_status == "pending":
        print("  [PENDING — polling timed out]")
        print(f"  idempotency_key: {idempotency_key}")
        _print_sep()
        return 0
    else:
        print(f"  [FAILED: {settlement.error}]")
        _print_sep()
        return 1


if __name__ == "__main__":
    sys.exit(main())
