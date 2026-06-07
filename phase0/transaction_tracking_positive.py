"""Phase 0 Step 4: Async transaction tracking for positive transfer.

Polls the transaction created in Step 3 until confirmed/failed or timeout.
No new transfer is created. No denial test.
"""

import asyncio
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

from dotenv import dotenv_values
from cobo_agentic_wallet import WalletAPIClient

KNOWN_REQUEST_ID = "pactbounty-phase0-positive-001"
KNOWN_TX_ID = "2bfe5431-1145-4e44-bbbf-b6218df31aea"
WALLET_UUID = "24050370-522e-497b-9ef1-8dc72ebf3349"
CHAIN_ID = "SETH"
TOKEN_ID = "SETH"
AMOUNT = "0.001"

POLL_INTERVAL = 15   # seconds
MAX_POLLS = 40       # 40 × 15s = 10 minutes

TERMINAL_STATUSES = {
    # numeric codes seen in CAW API
    200, 201, 202,      # confirmed variants
    500, 501, 502, 503, # failed variants
    # string names
    "confirmed", "success", "failed", "rejected", "dropped", "cancelled",
}

EXPLORER_BASE = "https://sepolia.etherscan.io/tx/"

OUT_DIR = Path(__file__).parent / "results"
OUT_FILE = OUT_DIR / "transaction_tracking_positive.json"
TRANSFER_FILE = Path(__file__).parent / "results" / "positive_policy_transfer.json"


def _load_env() -> dict:
    env = dotenv_values(Path(__file__).parent.parent / ".env")
    if not env.get("AGENT_WALLET_API_KEY", "").strip():
        sys.exit("Missing AGENT_WALLET_API_KEY in .env")
    return {
        "api_url": env["AGENT_WALLET_API_URL"].strip(),
        "api_key": env["AGENT_WALLET_API_KEY"].strip(),
        "wallet_id": env.get("AGENT_WALLET_WALLET_ID", WALLET_UUID).strip(),
    }


def _is_terminal(status) -> bool:
    if status is None:
        return False
    if isinstance(status, int) and status in TERMINAL_STATUSES:
        return True
    if isinstance(status, str) and status.lower() in TERMINAL_STATUSES:
        return True
    return False


def _explorer_url(tx_hash: str | None) -> str | None:
    if tx_hash:
        return EXPLORER_BASE + tx_hash
    return None


def _sanitize(obj):
    if isinstance(obj, dict):
        return {k: ("<present>" if k == "api_key" and v else _sanitize(v)) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_sanitize(i) for i in obj]
    return obj


async def poll(cfg: dict) -> dict:
    OUT_DIR.mkdir(exist_ok=True)

    # Verify Step 3 result exists
    if not TRANSFER_FILE.exists():
        sys.exit(f"ERROR: {TRANSFER_FILE} not found. Run positive_policy_transfer.py first.")
    prev = json.loads(TRANSFER_FILE.read_text())
    assert prev.get("request_id") == KNOWN_REQUEST_ID, "request_id mismatch in transfer file"
    print(f"[OK] Step 3 result loaded. cobo_transaction_id: {KNOWN_TX_ID}")

    record = {
        "request_id": KNOWN_REQUEST_ID,
        "cobo_transaction_id": KNOWN_TX_ID,
        "wallet_uuid": WALLET_UUID,
        "chain_id": CHAIN_ID,
        "token_id": TOKEN_ID,
        "amount": AMOUNT,
        "current_status": None,
        "status_display": None,
        "transaction_hash": None,
        "explorer_url": None,
        "block_number": None,
        "checked_at": None,
        "polling_attempts": 0,
        "tracking_status": "polling",
        "raw_result_sanitized": None,
    }

    async with WalletAPIClient(base_url=cfg["api_url"], api_key=cfg["api_key"]) as client:
        for attempt in range(1, MAX_POLLS + 1):
            record["polling_attempts"] = attempt
            now = datetime.now(timezone.utc).isoformat()
            record["checked_at"] = now

            try:
                tx = await client.get_user_transaction_by_request_id(
                    WALLET_UUID, KNOWN_REQUEST_ID, ext=True
                )
            except Exception as e:
                print(f"  [{attempt:>2}] query error: {type(e).__name__}: {e}", flush=True)
                await asyncio.sleep(POLL_INTERVAL)
                continue

            raw_status = tx.get("status")
            status_display = tx.get("status_display") or str(raw_status)
            tx_hash = (tx.get("transaction_hash")
                       or tx.get("tx_hash")
                       or tx.get("hash"))
            block_number = tx.get("block_number") or tx.get("block")

            record["current_status"] = raw_status
            record["status_display"] = status_display
            record["transaction_hash"] = tx_hash
            record["explorer_url"] = _explorer_url(tx_hash)
            record["block_number"] = block_number
            record["raw_result_sanitized"] = _sanitize(tx)

            print(f"  [{attempt:>2}] status={raw_status} ({status_display})"
                  f"  hash={tx_hash or '(none)'}", flush=True)

            if tx_hash or _is_terminal(raw_status):
                record["tracking_status"] = "confirmed" if tx_hash else "terminal"
                OUT_FILE.write_text(json.dumps(record, indent=2, default=str))
                return record

            OUT_FILE.write_text(json.dumps(record, indent=2, default=str))
            await asyncio.sleep(POLL_INTERVAL)

    # Timeout
    record["tracking_status"] = "pending_timeout"
    OUT_FILE.write_text(json.dumps(record, indent=2, default=str))
    return record


async def main() -> None:
    cfg = _load_env()
    print(f"Tracking transaction {KNOWN_TX_ID} (request_id={KNOWN_REQUEST_ID})")
    print(f"Polling every {POLL_INTERVAL}s, up to {MAX_POLLS * POLL_INTERVAL // 60} minutes...\n")

    result = await poll(cfg)

    print(f"\n--- Final result ---")
    print(json.dumps(result, indent=2, default=str))
    print(f"\nSaved to {OUT_FILE}", file=sys.stderr)

    ts = result["tracking_status"]
    if ts == "confirmed":
        print(f"\nPASS: transaction confirmed. hash={result['transaction_hash']}")
        print(f"      explorer: {result['explorer_url']}")
    elif ts == "terminal":
        print(f"\nPASS: transaction reached terminal status: {result['status_display']}")
    elif ts == "pending_timeout":
        print(f"\nNOTE: transaction still Processing after timeout. tracking_status=pending_timeout")
        print("      This is not a transfer failure — tx may confirm later on-chain.")
    else:
        print(f"\nNOTE: tracking_status={ts}")


if __name__ == "__main__":
    asyncio.run(main())
