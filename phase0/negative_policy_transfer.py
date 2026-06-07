"""Phase 0 Step 5: Negative policy test.

Submits an over-limit transfer using the active pact-scoped API key.
Expects CAW policy to deny the request. No new successful transfer.
No new Pact. No business logic. No Streamlit.
"""

import asyncio
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

from dotenv import dotenv_values
from cobo_agentic_wallet import WalletAPIClient
from cobo_agentic_wallet.errors import PolicyDeniedError, APIError

PACT_ID = "94981efb-5ab7-47e3-970b-a9177da3f534"
WALLET_UUID = "24050370-522e-497b-9ef1-8dc72ebf3349"
CHAIN_ID = "SETH"
TOKEN_ID = "SETH"
# Policy denies amount > 0.001 — use 0.002 to trigger denial
OVER_LIMIT_AMOUNT = "0.002"
REQUEST_ID = "pactbounty-phase0-negative-001"

OUT_DIR = Path(__file__).parent / "results"
OUT_FILE = OUT_DIR / "negative_policy_transfer.json"
APPROVAL_FILE = Path(__file__).parent / "results" / "pact_approval_check.json"


def _load_env() -> dict:
    env = dotenv_values(Path(__file__).parent.parent / ".env")
    missing = [k for k in ("AGENT_WALLET_API_URL", "AGENT_WALLET_API_KEY",
                            "AGENT_WALLET_WALLET_ID", "CAW_TEST_RECIPIENT_ADDRESS")
               if not env.get(k, "").strip()]
    if missing:
        sys.exit(f"Missing required .env values: {', '.join(missing)}")
    return {
        "api_url": env["AGENT_WALLET_API_URL"].strip(),
        "api_key": env["AGENT_WALLET_API_KEY"].strip(),
        "wallet_id": env["AGENT_WALLET_WALLET_ID"].strip(),
        "chain_id": env.get("CAW_CHAIN_ID", CHAIN_ID).strip(),
        "token_id": env.get("CAW_TOKEN_ID", TOKEN_ID).strip(),
        "dst_addr": env["CAW_TEST_RECIPIENT_ADDRESS"].strip(),
    }


async def main() -> None:
    cfg = _load_env()
    OUT_DIR.mkdir(exist_ok=True)

    # P0: Confirm pact still active
    if not APPROVAL_FILE.exists():
        sys.exit(f"ERROR: {APPROVAL_FILE} not found.")
    saved_status = json.loads(APPROVAL_FILE.read_text()).get("final_status", "")
    if saved_status != "active":
        sys.exit(f"ERROR: pact final_status='{saved_status}', expected 'active'.")

    print(f"[OK] Pact pre-condition confirmed: status=active")

    async with WalletAPIClient(base_url=cfg["api_url"], api_key=cfg["api_key"]) as owner_client:
        pact = await owner_client.get_pact(PACT_ID)

    live_status = pact.get("status", "")
    deny_limit = pact.get("spec", {}).get("policies", [{}])[0].get("rules", {}).get("deny_if", {}).get("amount_gt")
    raw_pact_key = pact.get("api_key")

    if live_status != "active":
        sys.exit(f"ERROR: live pact status='{live_status}', expected 'active'.")
    if not raw_pact_key:
        sys.exit("ERROR: pact-scoped api_key absent.")

    print(f"[OK] Live pact status: {live_status}")
    print(f"[OK] Policy deny_if.amount_gt: {deny_limit}")
    print(f"[OK] pact-scoped api_key present (not printed)")
    print(f"[OK] Using test network: chain_id={cfg['chain_id']}")

    # Get src_addr
    async with WalletAPIClient(base_url=cfg["api_url"], api_key=cfg["api_key"]) as owner_client:
        addrs = await owner_client.list_wallet_addresses(cfg["wallet_id"])
    eth_addrs = [a for a in addrs if cfg["chain_id"] in a.get("compatible_chains", [])]
    if not eth_addrs:
        sys.exit(f"ERROR: No address compatible with chain {cfg['chain_id']}")
    src_addr = eth_addrs[0]["address"]

    # P0: Submit over-limit transfer — expect PolicyDeniedError
    print(f"\nSubmitting over-limit transfer: {OVER_LIMIT_AMOUNT} {TOKEN_ID} "
          f"(limit is {deny_limit}) ...", flush=True)

    record = {
        "test_type": "negative_policy",
        "pact_id": PACT_ID,
        "request_id": REQUEST_ID,
        "wallet_uuid": WALLET_UUID,
        "chain_id": cfg["chain_id"],
        "token_id": cfg["token_id"],
        "amount_attempted": OVER_LIMIT_AMOUNT,
        "policy_deny_limit": deny_limit,
        "dst_addr": cfg["dst_addr"],
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "denial_confirmed": False,
        "denial_source": None,
        "denial_code": None,
        "denial_reason": None,
        "denial_details": None,
        "denial_suggestion": None,
        "error_type": None,
        "http_status": None,
        "no_successful_transfer": True,
        "tracking_status": None,
        "negative_test_passed": False,
        "raw_error_sanitized": None,
    }

    try:
        async with WalletAPIClient(base_url=cfg["api_url"], api_key=raw_pact_key) as pact_client:
            await pact_client.transfer_tokens(
                cfg["wallet_id"],
                dst_addr=cfg["dst_addr"],
                amount=OVER_LIMIT_AMOUNT,
                token_id=cfg["token_id"],
                chain_id=cfg["chain_id"],
                src_addr=src_addr,
                request_id=REQUEST_ID,
                description="PactBounty Phase 0 negative policy test — over limit",
            )
        # If we get here, the transfer was NOT denied — fail the test
        record["denial_confirmed"] = False
        record["tracking_status"] = "unexpected_success"
        record["negative_test_passed"] = False
        record["no_successful_transfer"] = False
        print("FAIL: Transfer succeeded unexpectedly — policy did not deny.")

    except PolicyDeniedError as e:
        denial = e.denial
        record["denial_confirmed"] = True
        record["denial_source"] = "PolicyDeniedError"
        record["denial_code"] = getattr(denial, "code", None)
        record["denial_reason"] = getattr(denial, "reason", None)
        record["denial_details"] = getattr(denial, "details", None)
        record["denial_suggestion"] = getattr(denial, "suggestion", None)
        record["error_type"] = "PolicyDeniedError"
        record["http_status"] = 403
        record["tracking_status"] = "denied_by_policy"
        record["negative_test_passed"] = True
        record["no_successful_transfer"] = True
        record["raw_error_sanitized"] = {
            "code": record["denial_code"],
            "reason": record["denial_reason"],
            "suggestion": record["denial_suggestion"],
        }
        print(f"[OK] PolicyDeniedError received — policy denial confirmed.")
        print(f"     code:       {record['denial_code']}")
        print(f"     reason:     {record['denial_reason']}")
        print(f"     suggestion: {record['denial_suggestion']}")

    except APIError as e:
        # Some CAW deployments return 403/422 as APIError rather than PolicyDeniedError
        status_code = getattr(e, "status_code", None) or getattr(e, "status", None)
        body = str(e)
        is_denial = (status_code in (403, 422) or
                     "policy" in body.lower() or
                     "denied" in body.lower() or
                     "exceed" in body.lower() or
                     "deny" in body.lower())

        record["denial_confirmed"] = is_denial
        record["denial_source"] = "APIError"
        record["error_type"] = "APIError"
        record["http_status"] = status_code
        record["denial_reason"] = body[:500]
        record["tracking_status"] = "denied_by_policy" if is_denial else "api_error"
        record["negative_test_passed"] = is_denial
        record["no_successful_transfer"] = True
        record["raw_error_sanitized"] = {
            "error_type": "APIError",
            "http_status": status_code,
            "body_excerpt": body[:500],
        }

        if is_denial:
            print(f"[OK] APIError({status_code}) received — interpreted as policy denial.")
            print(f"     body: {body[:300]}")
        else:
            print(f"WARN: APIError({status_code}) received but not a clear policy denial.")
            print(f"      body: {body[:300]}")

    except Exception as e:
        record["error_type"] = type(e).__name__
        record["denial_reason"] = str(e)[:500]
        record["tracking_status"] = "unexpected_error"
        record["negative_test_passed"] = False
        record["raw_error_sanitized"] = {"error_type": type(e).__name__, "error": str(e)[:500]}
        print(f"ERROR: {type(e).__name__}: {e}")

    # P1: Verify no successful on-chain transaction for this request_id
    print(f"\nVerifying no successful transaction for request_id={REQUEST_ID}...", flush=True)
    try:
        async with WalletAPIClient(base_url=cfg["api_url"], api_key=cfg["api_key"]) as owner_client:
            tx = await owner_client.get_user_transaction_by_request_id(
                cfg["wallet_id"], REQUEST_ID, ext=False
            )
        tx_hash = tx.get("transaction_hash") or tx.get("tx_hash")
        tx_status = tx.get("status_display") or str(tx.get("status"))
        record["linked_tx_status"] = tx_status
        record["linked_tx_hash"] = tx_hash
        if tx_hash:
            record["no_successful_transfer"] = False
            print(f"WARN: transaction_hash found: {tx_hash} — unexpected for a denied request.")
        else:
            print(f"[OK] No transaction_hash for this request_id. status={tx_status}")
    except Exception as e:
        # 404 is expected — request was denied so no tx record exists
        record["linked_tx_status"] = f"{type(e).__name__}: {str(e)[:200]}"
        record["linked_tx_hash"] = None
        print(f"[OK] No transaction record found ({type(e).__name__}) — expected for denied request.")

    OUT_FILE.write_text(json.dumps(record, indent=2, default=str))
    print(f"\n{json.dumps(record, indent=2, default=str)}")
    print(f"\nSaved to {OUT_FILE}", file=sys.stderr)

    if record["negative_test_passed"]:
        print("\nPASS: Negative policy test passed — over-limit transfer was denied by CAW policy.")
    else:
        print(f"\nFAIL: tracking_status={record['tracking_status']}")
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
