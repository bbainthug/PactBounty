"""Phase 0 read-only smoke test for Cobo Agentic Wallet SDK."""

import asyncio
import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from dotenv import dotenv_values
from cobo_agentic_wallet import WalletAPIClient


# ---------------------------------------------------------------------------
# Config helpers (imported by tests/test_phase0_smoke.py)
# ---------------------------------------------------------------------------

def redact_secret(value: str) -> str:
    if not value:
        return "<empty>"
    if len(value) <= 6:
        return "***"
    return f"{value[:4]}...{value[-4:]}"


def require_value(env: dict, key: str) -> str:
    val = env.get(key, "").strip()
    if not val:
        sys.exit(f"Missing required .env values: {key}")
    return val


@dataclass
class CAWConfig:
    api_url: str
    api_key: str
    wallet_id: str
    chain_id: str
    token_id: str
    test_recipient_address: str

    def safe_summary(self) -> dict:
        return {
            "api_url": self.api_url,
            "api_key": redact_secret(self.api_key),
            "wallet_id": self.wallet_id,
            "chain_id": self.chain_id,
            "token_id": self.token_id,
            "test_recipient_address": self.test_recipient_address,
        }


def load_config(env_file: Optional[Path] = None) -> CAWConfig:
    if env_file is None:
        env_file = Path(__file__).parent.parent / ".env"
    env = dotenv_values(env_file)

    missing = [k for k in ("AGENT_WALLET_API_KEY", "AGENT_WALLET_WALLET_ID") if not env.get(k, "").strip()]
    if missing:
        sys.exit(f"Missing required .env values: {', '.join(missing)}")

    return CAWConfig(
        api_url=env.get("AGENT_WALLET_API_URL", "https://api.agenticwallet.cobo.com").strip(),
        api_key=env["AGENT_WALLET_API_KEY"].strip(),
        wallet_id=env["AGENT_WALLET_WALLET_ID"].strip(),
        chain_id=env.get("CAW_CHAIN_ID", "SETH").strip(),
        token_id=env.get("CAW_TOKEN_ID", "SETH").strip(),
        test_recipient_address=env.get("CAW_TEST_RECIPIENT_ADDRESS", "").strip(),
    )


# ---------------------------------------------------------------------------
# Main smoke test
# ---------------------------------------------------------------------------

async def run_smoke() -> dict:
    cfg = load_config()

    results: dict = {
        "wallet_uuid": cfg.wallet_id,
        "chain_id": cfg.chain_id,
        "token_id": cfg.token_id,
        "api_url": cfg.api_url,
        "address": None,
        "balance": None,
        "calls": {},
    }

    async with WalletAPIClient(base_url=cfg.api_url, api_key=cfg.api_key) as client:

        # list_wallets
        try:
            wallets = await client.list_wallets(limit=10)
            results["calls"]["list_wallets"] = {
                "status": "ok",
                "count": len(wallets),
                "wallets": [
                    {"uuid": w.get("uuid"), "name": w.get("name"), "wallet_type": w.get("wallet_type"), "status": w.get("status")}
                    for w in wallets
                ],
            }
        except Exception as e:
            results["calls"]["list_wallets"] = {"status": "error", "error_type": type(e).__name__, "error": str(e)}

        # get_wallet
        try:
            w = await client.get_wallet(cfg.wallet_id)
            results["calls"]["get_wallet"] = {
                "status": "ok",
                "uuid": w.get("uuid"),
                "name": w.get("name"),
                "wallet_type": w.get("wallet_type"),
                "wallet_status": w.get("status"),
            }
        except Exception as e:
            results["calls"]["get_wallet"] = {"status": "error", "error_type": type(e).__name__, "error": str(e)}

        # list_wallet_addresses
        address = None
        try:
            addrs = await client.list_wallet_addresses(cfg.wallet_id)
            # prefer ETH/SETH address
            eth_addrs = [a for a in addrs if cfg.chain_id in a.get("compatible_chains", [])]
            chosen = eth_addrs[0] if eth_addrs else (addrs[0] if addrs else None)
            if chosen:
                address = chosen.get("address")
                results["address"] = address
            results["calls"]["list_wallet_addresses"] = {
                "status": "ok",
                "count": len(addrs),
                "addresses": [
                    {"address": a.get("address"), "chain_type": a.get("chain_type"), "compatible_chains": a.get("compatible_chains")}
                    for a in addrs
                ],
            }
        except Exception as e:
            results["calls"]["list_wallet_addresses"] = {"status": "error", "error_type": type(e).__name__, "error": str(e)}

        # list_balances
        try:
            balances = await client.list_balances(
                wallet_uuid=cfg.wallet_id,
                chain_id=cfg.chain_id,
                token_id=cfg.token_id,
                limit=10,
            )
            bal_list = [
                {
                    "token_id": b.get("token_id"),
                    "chain_id": b.get("chain_id"),
                    "address": b.get("address"),
                    "amount": b.get("amount"),
                    "total": b.get("total"),
                    "pending": b.get("pending"),
                }
                for b in balances
            ]
            results["calls"]["list_balances"] = {"status": "ok", "balances": bal_list}
            if bal_list:
                results["balance"] = bal_list[0].get("total") or bal_list[0].get("amount")
                if not results["address"]:
                    results["address"] = bal_list[0].get("address")
        except Exception as e:
            results["calls"]["list_balances"] = {"status": "error", "error_type": type(e).__name__, "error": str(e)}

    ok = [k for k, v in results["calls"].items() if v.get("status") == "ok"]
    fail = [k for k, v in results["calls"].items() if v.get("status") == "error"]
    results["summary"] = {
        "passed": ok,
        "failed": fail,
        "overall": "PASS" if not fail else "PARTIAL" if ok else "FAIL",
    }
    return results


if __name__ == "__main__":
    results = asyncio.run(run_smoke())

    out_dir = Path(__file__).parent / "results"
    out_dir.mkdir(exist_ok=True)
    out_file = out_dir / "read_only_smoke.json"
    out_file.write_text(json.dumps(results, indent=2, default=str))

    print(json.dumps(results, indent=2, default=str))
    print(f"\nSaved to {out_file}", file=sys.stderr)
