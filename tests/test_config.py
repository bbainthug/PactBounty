"""Tests for pactbounty.config — config loading and secret protection."""

from pathlib import Path

import pytest

from pactbounty.config import CAWConfig, load_config, redact_secret, require_value


def test_load_config_reads_all_values(tmp_path: Path):
    env_file = tmp_path / ".env"
    env_file.write_text(
        "AGENT_WALLET_API_URL=https://api.example.test\n"
        "AGENT_WALLET_API_KEY=sk-test-secret-value\n"
        "AGENT_WALLET_WALLET_ID=wallet-123\n"
        "CAW_CHAIN_ID=SETH\n"
        "CAW_TOKEN_ID=SETH\n"
        "CAW_TEST_RECIPIENT_ADDRESS=0xabc\n",
        encoding="utf-8",
    )
    cfg = load_config(env_file)
    assert cfg.api_url == "https://api.example.test"
    assert cfg.wallet_id == "wallet-123"
    assert cfg.chain_id == "SETH"
    assert cfg.token_id == "SETH"
    assert cfg.test_recipient_address == "0xabc"


def test_load_config_api_key_not_in_safe_summary(tmp_path: Path):
    env_file = tmp_path / ".env"
    env_file.write_text(
        "AGENT_WALLET_API_KEY=sk-test-secret-value\n"
        "AGENT_WALLET_WALLET_ID=wallet-123\n",
        encoding="utf-8",
    )
    cfg = load_config(env_file)
    summary = cfg.safe_summary()
    assert summary["api_key"] != cfg.api_key
    assert "secret" not in summary["api_key"]
    assert summary["api_key"] == "sk-t...alue"


def test_load_config_rejects_missing_required(tmp_path: Path):
    env_file = tmp_path / ".env"
    env_file.write_text("AGENT_WALLET_API_URL=https://api.example.test\n", encoding="utf-8")
    with pytest.raises(SystemExit) as exc:
        load_config(env_file)
    assert "Missing required .env values" in str(exc.value)
    assert "AGENT_WALLET_API_KEY" in str(exc.value)


def test_load_config_defaults_api_url(tmp_path: Path):
    env_file = tmp_path / ".env"
    env_file.write_text(
        "AGENT_WALLET_API_KEY=caw_x\n"
        "AGENT_WALLET_WALLET_ID=w\n",
        encoding="utf-8",
    )
    cfg = load_config(env_file)
    assert cfg.api_url == "https://api.agenticwallet.cobo.com"


@pytest.mark.parametrize(
    ("secret", "expected"),
    [
        ("", "<empty>"),
        ("abc", "***"),
        ("abcdef", "***"),
        ("sk-test-secret-value", "sk-t...alue"),
        ("caw_abc123xyz", "caw_...3xyz"),
    ],
)
def test_redact_secret(secret: str, expected: str):
    assert redact_secret(secret) == expected


def test_require_value_strips_and_returns(tmp_env: dict = {"K": " val "}):
    assert require_value({"K": " val "}, "K") == "val"


def test_require_value_rejects_empty():
    with pytest.raises(SystemExit) as exc:
        require_value({"K": "  "}, "K")
    assert "K" in str(exc.value)


def test_require_value_rejects_missing():
    with pytest.raises(SystemExit) as exc:
        require_value({}, "MISSING_KEY")
    assert "MISSING_KEY" in str(exc.value)
