from pathlib import Path

import pytest

from phase0.phase0_smoke import load_config, redact_secret, require_value


def test_load_config_reads_required_caw_values_without_exposing_key(tmp_path: Path):
    env_file = tmp_path / ".env"
    env_file.write_text(
        "\n".join(
            [
                "AGENT_WALLET_API_URL=https://api.example.test",
                "AGENT_WALLET_API_KEY=sk-test-secret-value",
                "AGENT_WALLET_WALLET_ID=wallet-123",
                "CAW_CHAIN_ID=SETH",
                "CAW_TOKEN_ID=SETH",
                "CAW_TEST_RECIPIENT_ADDRESS=0xabc",
            ]
        ),
        encoding="utf-8",
    )

    config = load_config(env_file)

    assert config.api_url == "https://api.example.test"
    assert config.wallet_id == "wallet-123"
    assert config.chain_id == "SETH"
    assert config.token_id == "SETH"
    assert config.test_recipient_address == "0xabc"
    assert config.safe_summary()["api_key"] == "sk-t...alue"


def test_load_config_rejects_missing_required_values(tmp_path: Path):
    env_file = tmp_path / ".env"
    env_file.write_text("AGENT_WALLET_API_URL=https://api.example.test\n", encoding="utf-8")

    with pytest.raises(SystemExit) as exc:
        load_config(env_file)

    assert "Missing required .env values" in str(exc.value)
    assert "AGENT_WALLET_API_KEY" in str(exc.value)


@pytest.mark.parametrize(
    ("secret", "expected"),
    [
        ("", "<empty>"),
        ("abc", "***"),
        ("sk-test-secret-value", "sk-t...alue"),
    ],
)
def test_redact_secret(secret: str, expected: str):
    assert redact_secret(secret) == expected


def test_require_value_strips_whitespace_and_rejects_empty():
    assert require_value({"KEY": " value "}, "KEY") == "value"

    with pytest.raises(SystemExit) as exc:
        require_value({"KEY": " "}, "KEY")

    assert "KEY" in str(exc.value)
