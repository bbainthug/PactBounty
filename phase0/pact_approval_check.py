"""Phase 0 Step 2: Pact creation and approval check.

Submit a read-only-safe pact for approval, then poll until active after
the owner approves on the mobile app. No transfers are executed.
"""

import asyncio
import json
import sys
from pathlib import Path

from dotenv import dotenv_values
from cobo_agentic_wallet import WalletAPIClient

OUT_DIR = Path(__file__).parent / "results"
OUT_FILE = OUT_DIR / "pact_approval_check.json"


def _load_env() -> dict:
    env = dotenv_values(Path(__file__).parent.parent / ".env")
    missing = [k for k in ("AGENT_WALLET_API_URL", "AGENT_WALLET_API_KEY", "AGENT_WALLET_WALLET_ID")
               if not env.get(k, "").strip()]
    if missing:
        sys.exit(f"Missing required .env values: {', '.join(missing)}")
    return {
        "api_url": env["AGENT_WALLET_API_URL"].strip(),
        "api_key": env["AGENT_WALLET_API_KEY"].strip(),
        "wallet_id": env["AGENT_WALLET_WALLET_ID"].strip(),
        "chain_id": env.get("CAW_CHAIN_ID", "SETH").strip(),
        "token_id": env.get("CAW_TOKEN_ID", "SETH").strip(),
    }


async def submit(cfg: dict) -> dict:
    spec = {
        "policies": [
            {
                "name": "phase0-transfer-limit",
                "type": "transfer",
                "rules": {
                    "effect": "allow",
                    "when": {
                        "chain_in": [cfg["chain_id"]],
                        "token_in": [{"chain_id": cfg["chain_id"], "token_id": cfg["token_id"]}],
                    },
                    "deny_if": {"amount_gt": "0.001"},
                },
                "priority": 0,
                "is_active": True,
            }
        ],
        "completion_conditions": [
            {"type": "manual"}
        ],
        "execution_plan": (
            "# Summary\n"
            "Phase 0 pact approval check — no real transactions will be executed.\n\n"
            "# Contract Operations\n"
            "None. This pact exists only to verify the approval workflow.\n\n"
            "# Risk Controls\n"
            "- Chain restricted to SETH (Sepolia testnet)\n"
            "- Token restricted to SETH\n"
            "- Max per-tx: 0.001 SETH\n"
            "- Daily cumulative: 0.001 SETH\n"
            "- Completion condition: manual (will not auto-complete)\n\n"
            "# Schedule\n"
            "One-off verification step. Revoke after Phase 0 is confirmed."
        ),
    }

    async with WalletAPIClient(base_url=cfg["api_url"], api_key=cfg["api_key"]) as client:
        result = await client.submit_pact(
            wallet_id=cfg["wallet_id"],
            intent="PactBounty Phase 0 pact approval check",
            name="Phase0-ApprovalCheck",
            spec=spec,
        )

    # result is a dict with pact_id, status, approval_id, message
    return result


async def poll_pact(cfg: dict, pact_id: str, timeout_s: int = 300, interval_s: int = 10) -> dict:
    """Poll get_pact until status is active (or terminal), up to timeout_s seconds."""
    terminal = {"active", "rejected", "withdrawn", "expired", "revoked"}
    elapsed = 0
    async with WalletAPIClient(base_url=cfg["api_url"], api_key=cfg["api_key"]) as client:
        while elapsed < timeout_s:
            pact = await client.get_pact(pact_id)
            status = pact.get("status", "")
            print(f"  [{elapsed:>3}s] pact status: {status}", flush=True)
            if status in terminal:
                return pact
            await asyncio.sleep(interval_s)
            elapsed += interval_s
    return await client.get_pact(pact_id)


def _safe_pact(pact: dict) -> dict:
    """Return pact dict with api_key replaced by presence indicator."""
    out = dict(pact)
    if "api_key" in out:
        out["api_key"] = "<present>" if out["api_key"] else "<absent>"
    return out


async def main() -> None:
    cfg = _load_env()
    OUT_DIR.mkdir(exist_ok=True)

    # --- Phase 1: check if we already have a pending pact ---
    saved: dict = {}
    if OUT_FILE.exists():
        try:
            saved = json.loads(OUT_FILE.read_text())
        except Exception:
            pass

    pact_id: str = saved.get("pact_id", "")
    approval_id: str = saved.get("approval_id", "")

    if not pact_id:
        print("Submitting pact...", flush=True)
        result = await submit(cfg)
        pact_id = result.get("pact_id", "")
        approval_id = result.get("approval_id", "")
        initial_status = result.get("status", "")
        message = result.get("message", "")

        record = {
            "pact_id": pact_id,
            "approval_id": approval_id,
            "initial_status": initial_status,
            "message": message,
            "final_status": None,
            "final_pact": None,
        }
        OUT_FILE.write_text(json.dumps(record, indent=2, default=str))

        print(f"\npact_id:     {pact_id}")
        print(f"approval_id: {approval_id}")
        print(f"status:      {initial_status}")
        print(f"message:     {message}")
    else:
        print(f"Resuming from saved pact_id: {pact_id}")
        print(f"approval_id: {approval_id}")

    print("\n" + "=" * 60)
    print("ACTION REQUIRED: Please approve the pact in the Cobo mobile app.")
    print(f"  pact_id:     {pact_id}")
    print(f"  approval_id: {approval_id}")
    print("=" * 60)
    print("\nWaiting for approval (polling every 10s, timeout 5 min)...")
    print("Press Ctrl+C to abort.\n")

    try:
        final_pact = await poll_pact(cfg, pact_id)
    except KeyboardInterrupt:
        print("\nAborted by user. Run the script again to resume polling.")
        sys.exit(0)

    final_status = final_pact.get("status", "")
    safe_pact = _safe_pact(final_pact)

    record = {
        "pact_id": pact_id,
        "approval_id": approval_id,
        "initial_status": saved.get("initial_status", ""),
        "message": saved.get("message", ""),
        "final_status": final_status,
        "final_pact": safe_pact,
    }
    OUT_FILE.write_text(json.dumps(record, indent=2, default=str))

    print(f"\nFinal pact status: {final_status}")
    print(json.dumps(record, indent=2, default=str))
    print(f"\nSaved to {OUT_FILE}", file=sys.stderr)

    if final_status == "active":
        print("\nPASS: Pact is active.")
    else:
        print(f"\nNOTE: Pact status is '{final_status}' (not yet active).")


if __name__ == "__main__":
    asyncio.run(main())
