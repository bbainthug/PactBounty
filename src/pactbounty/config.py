"""Centralised configuration loading with secret protection.

All other modules should import from here rather than reading .env directly.
"""

import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from dotenv import dotenv_values

_REQUIRED = ("AGENT_WALLET_API_KEY", "AGENT_WALLET_WALLET_ID")
_PROJECT_ROOT = Path(__file__).parent.parent.parent  # src/pactbounty -> src -> root


def redact_secret(value: str) -> str:
    """Return a safe display string — never the real secret."""
    if not value:
        return "<empty>"
    if len(value) <= 6:
        return "***"
    return f"{value[:4]}...{value[-4:]}"


def require_value(env: dict, key: str) -> str:
    """Return stripped value or exit with a clear message."""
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
        """Return config dict safe for logging — api_key is redacted."""
        return {
            "api_url": self.api_url,
            "api_key": redact_secret(self.api_key),
            "wallet_id": self.wallet_id,
            "chain_id": self.chain_id,
            "token_id": self.token_id,
            "test_recipient_address": self.test_recipient_address,
        }


def load_config(env_file: Optional[Path] = None) -> CAWConfig:
    """Load CAW config from .env file.

    Args:
        env_file: Path to .env file. Defaults to <project-root>/.env.

    Exits with a clear message if any required key is missing.
    """
    if env_file is None:
        env_file = _PROJECT_ROOT / ".env"
    env = dotenv_values(env_file)

    missing = [k for k in _REQUIRED if not env.get(k, "").strip()]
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
