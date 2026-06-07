"""Phase 0 Step 3: Positive policy transfer test.

Uses the pact-scoped API key from the active pact to submit a small
SETH transfer within the approved policy boundary. No denial test.
No business logic.
"""

import asyncio
import json
import sys
from pathlib import Path

from dotenv import dotenv_values
from cobo_agentic_wallet import WalletAPIClient

PACT_ID = "94981efb-5ab7-47e3-970b-a9177da3f534"
REQUEST_ID = "pactbounty-phase0-positive-001"
AMOUNT = "0.001"

OUT_DIR = Path(__file__).parent / "results"
OUT_FILE = OUT_DIR / "positive_policy_transfer.json"
APPROVAL_FILE = Path(__file__).parent / "results" / "pact_approval_check.json"


def _load_env() -> dict:
    env = dotenv_values(Path(__file__).parent.parent / ".env")
    missing = [k for k in ("AGENT_WALLET_API_URL", "AGENT_WALLET_API_KEY", "AGENT_WALLET_WALLET_ID",
                            "CAW_TEST_RECIPIENT_ADDRESS")
               if not env.get(k, "").strip()]
    if missing:
        sys.exit(f"Missing required .env values: {', '.join(missing)}")
    return {
        "api_url": env["AGENT_WALLET_API_URL"].strip(),
        "api_key": env["AGENT_WALLET_API_KEY"].strip(),
        "wallet_id": env["AGENT_WALLET_WALLET_ID"].strip(),
        "chain_id": env.get("CAW_CHAIN_ID", "SETH").strip(),
        "token_id": env.get("CAW_TOKEN_ID", "SETH").strip(),
        "dst_addr": env["CAW_TEST_RECIPIENT_ADDRESS"].strip(),
    }


def _sanitize(result: dict) -> dict:
    """Return a copy with any api_key replaced by presence indicator."""
    out = {}
    for k, v in result.items():
        if k == "api_key":
            out[k] = "<present>" if v else "<absent>"
        elif isinstance(v, dict):
            out[k] = _sanitize(v)
        else:
            out[k] = v
    return out


async def main() -> None:
    cfg = _load_env()
    OUT_DIR.mkdir(exist_ok=True)

    # Step 1: Confirm pact is active from saved result
    if not APPROVAL_FILE.exists():
        sys.exit(f"ERROR: {APPROVAL_FILE} not found. Run pact_approval_check.py first.")

    approval = json.loads(APPROVAL_FILE.read_text())
    saved_status = approval.get("final_status", "")
    if saved_status != "active":
        sys.exit(f"ERROR: pact final_status is '{saved_status}', expected 'active'. Approve pact first.")

    print(f"[OK] pact_status confirmed: {saved_status}")

    # Step 2: Fetch pact to get pact-scoped api_key
    print(f"Fetching pact {PACT_ID} for scoped key...", flush=True)
    async with WalletAPIClient(base_url=cfg["api_url"], api_key=cfg["api_key"]) as owner_client:
        pact = await owner_client.get_pact(PACT_ID)

    raw_pact_key = pact.get("api_key")
    if not raw_pact_key:
        sys.exit("ERROR: pact-scoped api_key is absent. Pact may not have been approved yet.")

    print("[OK] pact-scoped api_key present (not printed)")

    # Step 2b: Get source address
    print("Fetching source address...", flush=True)
    async with WalletAPIClient(base_url=cfg["api_url"], api_key=cfg["api_key"]) as owner_client:
        addrs = await owner_client.list_wallet_addresses(cfg["wallet_id"])
    eth_addrs = [a for a in addrs if cfg["chain_id"] in a.get("compatible_chains", [])]
    if not eth_addrs:
        sys.exit(f"ERROR: No address compatible with chain {cfg['chain_id']}")
    src_addr = eth_addrs[0]["address"]
    print(f"[OK] src_addr: {src_addr}")

    # Step 3: Transfer using pact-scoped api_key
    print(f"Submitting transfer: {AMOUNT} {cfg['token_id']} {src_addr} -> {cfg['dst_addr']}", flush=True)

    transfer_result = None
    sdk_status = "error"
    error_info = None

    try:
        async with WalletAPIClient(base_url=cfg["api_url"], api_key=raw_pact_key) as pact_client:
            transfer_result = await pact_client.transfer_tokens(
                cfg["wallet_id"],
                dst_addr=cfg["dst_addr"],
                amount=AMOUNT,
                token_id=cfg["token_id"],
                chain_id=cfg["chain_id"],
                src_addr=src_addr,
                request_id=REQUEST_ID,
                description="PactBounty Phase 0 positive policy transfer",
            )
        sdk_status = "ok"
    except Exception as e:
        error_info = {"error_type": type(e).__name__, "error": str(e)}
        print(f"ERROR: {type(e).__name__}: {e}", file=sys.stderr)

    # Step 4: Build output record (no api_key plaintext)
    safe_result = _sanitize(transfer_result) if isinstance(transfer_result, dict) else transfer_result

    cobo_tx_id = None
    tx_hash = None
    if isinstance(transfer_result, dict):
        cobo_tx_id = (transfer_result.get("cobo_transaction_id")
                      or transfer_result.get("transaction_id")
                      or transfer_result.get("id"))
        tx_hash = (transfer_result.get("transaction_hash")
                   or transfer_result.get("tx_hash")
                   or transfer_result.get("hash"))

    record = {
        "pact_id": PACT_ID,
        "request_id": REQUEST_ID,
        "wallet_uuid": cfg["wallet_id"],
        "chain_id": cfg["chain_id"],
        "token_id": cfg["token_id"],
        "amount": AMOUNT,
        "dst_addr": cfg["dst_addr"],
        "sdk_call_status": sdk_status,
        "cobo_transaction_id": cobo_tx_id,
        "transaction_hash": tx_hash,
        "error": error_info,
        "raw_result_sanitized": safe_result,
    }

    OUT_FILE.write_text(json.dumps(record, indent=2, default=str))

    print(json.dumps(record, indent=2, default=str))
    print(f"\nSaved to {OUT_FILE}", file=sys.stderr)

    if sdk_status == "ok":
        print("\nPASS: transfer_tokens call succeeded.")
    else:
        print(f"\nFAIL: transfer_tokens call failed — see error above.")
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
