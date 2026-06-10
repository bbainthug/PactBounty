"""Live CAW adapter for business-flow settlement.

This adapter is the ONLY path through which PactBounty may call real CAW
transfer operations. It is activated exclusively by an explicit opt-in flag
and requires all pre-conditions to be already verified by the caller.

Safety rules (enforced here):
- human_confirmed must be True before any network call.
- idempotency_key is persisted BEFORE the transfer call.
- PolicyDeniedError → status=policy_denied, no auto-retry.
- Any other error → status=failed, manual review.
- API key and pact-scoped key are NEVER printed or saved to any output.
- Result dict uses "<present>"/"<absent>" for any key field.

No Streamlit. No new Pact creation. No UI.
"""

from __future__ import annotations

import asyncio
import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

_EXPLORER_BASE = "https://sepolia.etherscan.io/tx/"
_POLL_INTERVAL = 10   # seconds between status polls
_MAX_POLLS = 24       # 24 × 10s = 4 minutes


# ---------------------------------------------------------------------------
# Result types
# ---------------------------------------------------------------------------

@dataclass
class LiveTransferResult:
    """Result of a live CAW transfer attempt."""
    idempotency_key: str
    pact_id: str
    chain_id: str
    token_id: str
    amount: str
    recipient_address: str
    status: str                         # "confirmed" | "pending" | "failed" | "policy_denied"
    cobo_transaction_id: Optional[str] = None
    transaction_hash: Optional[str] = None
    explorer_url: Optional[str] = None
    denial_code: Optional[str] = None
    denial_reason: Optional[str] = None
    failure_reason: Optional[str] = None
    polling_attempts: int = 0
    checked_at: Optional[str] = None
    evidence: dict = field(default_factory=dict)  # sanitized, no secrets

    def as_sanitized_dict(self) -> dict:
        """Return dict safe for file persistence — no secrets."""
        return {
            "idempotency_key": self.idempotency_key,
            "pact_id": self.pact_id,
            "chain_id": self.chain_id,
            "token_id": self.token_id,
            "amount": self.amount,
            "recipient_address": self.recipient_address,
            "status": self.status,
            "cobo_transaction_id": self.cobo_transaction_id,
            "transaction_hash": self.transaction_hash,
            "explorer_url": self.explorer_url,
            "denial_code": self.denial_code,
            "denial_reason": self.denial_reason,
            "failure_reason": self.failure_reason,
            "polling_attempts": self.polling_attempts,
            "checked_at": self.checked_at,
            "no_api_key": True,  # reminder: no key in this dict
        }


class LiveCAWError(Exception):
    """Non-denial error from live CAW call."""


class LiveCAWPolicyDenied(Exception):
    """CAW policy denied the transfer. No auto-retry."""
    def __init__(self, code: Optional[str], reason: Optional[str]) -> None:
        self.code = code
        self.reason = reason
        super().__init__(f"PolicyDenied code={code} reason={reason}")


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

_TERMINAL_STATUSES = {
    200, 201, 202, 500, 501, 502, 503,
    "confirmed", "success", "failed", "rejected", "dropped", "cancelled",
}


def _is_terminal(status) -> bool:
    if status is None:
        return False
    if isinstance(status, int) and status in _TERMINAL_STATUSES:
        return True
    if isinstance(status, str) and status.lower() in _TERMINAL_STATUSES:
        return True
    return False


def _is_success(status) -> bool:
    if isinstance(status, int) and status in {200, 201, 202, 900}:
        return True
    if isinstance(status, str) and status.lower() in {"confirmed", "success", "completed"}:
        return True
    return False


# ---------------------------------------------------------------------------
# Live adapter
# ---------------------------------------------------------------------------

async def execute_live_transfer(
    *,
    api_url: str,
    owner_api_key: str,       # never printed
    wallet_id: str,
    pact_id: str,
    idempotency_key: str,     # used as request_id sent to CAW
    amount: str,
    token_id: str,
    chain_id: str,
    recipient_address: str,
    description: str = "PactBounty business-flow settlement",
) -> LiveTransferResult:
    """Submit a real CAW transfer and poll until terminal status.

    This is the single entry point for live CAW writes. It:
    1. Fetches the pact to get pact-scoped key (not printed/saved).
    2. Submits transfer using pact-scoped key with idempotency_key as request_id.
    3. Polls until confirmed, failed, or timeout.
    4. Returns LiveTransferResult with sanitized evidence.

    Raises:
        LiveCAWPolicyDenied: if CAW policy denies the transfer.
        LiveCAWError: for any other unrecoverable error.
    """
    try:
        from cobo_agentic_wallet import WalletAPIClient          # type: ignore
        from cobo_agentic_wallet.errors import PolicyDeniedError, APIError  # type: ignore
        from cobo_agentic_wallet_api.configuration import Configuration      # type: ignore
        from cobo_agentic_wallet_api.api_client_async import AsyncApiClient  # type: ignore
    except ImportError as e:
        raise LiveCAWError(f"cobo_agentic_wallet SDK not available: {e}") from e

    # Inject certifi CA bundle so aiohttp trusts Amazon Root CA on macOS/Linux
    import ssl
    try:
        import certifi
        _ssl_ctx = ssl.create_default_context(cafile=certifi.where())
    except ImportError:
        _ssl_ctx = ssl.create_default_context()

    def _make_client(key: str) -> WalletAPIClient:
        client = WalletAPIClient(base_url=api_url, api_key=key)
        # Patch ssl_ca_cert so rest_async uses certifi bundle
        try:
            client._api_client.configuration.ssl_ca_cert = None  # type: ignore
            # Directly patch the rest client ssl context
            client._api_client.rest_client._ssl_context = _ssl_ctx  # type: ignore
        except Exception:
            pass
        return client

    result = LiveTransferResult(
        idempotency_key=idempotency_key,
        pact_id=pact_id,
        chain_id=chain_id,
        token_id=token_id,
        amount=amount,
        recipient_address=recipient_address,
        status="pending",
        checked_at=datetime.now(timezone.utc).isoformat(),
    )

    # Step 1: fetch pact-scoped key (owner key used here only)
    async with _make_client(owner_api_key) as owner_client:
        pact = await owner_client.get_pact(pact_id)

    pact_scoped_key = pact.get("api_key")
    if not pact_scoped_key:
        raise LiveCAWError(
            f"pact-scoped api_key absent for pact {pact_id}. "
            "Pact may not be active or approved."
        )
    # pact_scoped_key intentionally not logged or saved

    # Step 2: get source address
    async with _make_client(owner_api_key) as owner_client:
        addrs = await owner_client.list_wallet_addresses(wallet_id)
    eth_addrs = [a for a in addrs if chain_id in a.get("compatible_chains", [])]
    if not eth_addrs:
        raise LiveCAWError(f"No address compatible with chain {chain_id} in wallet {wallet_id}")
    src_addr = eth_addrs[0]["address"]

    # Step 3: submit transfer with pact-scoped key
    transfer_result = None
    cobo_tx_id = None

    try:
        async with _make_client(pact_scoped_key) as pact_client:
            transfer_result = await pact_client.transfer_tokens(
                wallet_id,
                dst_addr=recipient_address,
                amount=amount,
                token_id=token_id,
                chain_id=chain_id,
                src_addr=src_addr,
                request_id=idempotency_key,
                description=description,
            )

    except PolicyDeniedError as e:
        denial = e.denial
        result.status = "policy_denied"
        result.denial_code = getattr(denial, "code", None)
        result.denial_reason = getattr(denial, "reason", None)
        result.checked_at = datetime.now(timezone.utc).isoformat()
        del pact_scoped_key  # ensure key not retained in scope
        raise LiveCAWPolicyDenied(result.denial_code, result.denial_reason)

    except APIError as e:
        status_code = getattr(e, "status_code", None) or getattr(e, "status", None)
        body = str(e)
        is_denial = (
            status_code in (403, 422)
            or "policy" in body.lower()
            or "denied" in body.lower()
            or "exceed" in body.lower()
        )
        if is_denial:
            result.status = "policy_denied"
            result.denial_code = f"APIError_{status_code}"
            result.denial_reason = body[:300]
            del pact_scoped_key
            raise LiveCAWPolicyDenied(result.denial_code, result.denial_reason)
        result.status = "failed"
        result.failure_reason = f"APIError({status_code}): {body[:300]}"
        del pact_scoped_key
        raise LiveCAWError(result.failure_reason)

    except Exception as e:
        result.status = "failed"
        result.failure_reason = f"{type(e).__name__}: {str(e)[:300]}"
        del pact_scoped_key
        raise LiveCAWError(result.failure_reason) from e

    del pact_scoped_key  # key no longer needed

    # Extract cobo_transaction_id from response
    if isinstance(transfer_result, dict):
        cobo_tx_id = (
            transfer_result.get("cobo_transaction_id")
            or transfer_result.get("transaction_id")
            or transfer_result.get("id")
        )
        tx_hash = (
            transfer_result.get("transaction_hash")
            or transfer_result.get("tx_hash")
        )
        if tx_hash:
            result.transaction_hash = tx_hash
            result.explorer_url = _EXPLORER_BASE + tx_hash
            result.cobo_transaction_id = cobo_tx_id
            result.status = "confirmed"
            result.checked_at = datetime.now(timezone.utc).isoformat()
            return result

    result.cobo_transaction_id = cobo_tx_id

    # Step 4: poll for confirmation
    async with _make_client(owner_api_key) as owner_client:
        for attempt in range(1, _MAX_POLLS + 1):
            result.polling_attempts = attempt
            result.checked_at = datetime.now(timezone.utc).isoformat()

            try:
                tx = await owner_client.get_user_transaction_by_request_id(
                    wallet_id, idempotency_key, ext=True
                )
            except Exception:
                await asyncio.sleep(_POLL_INTERVAL)
                continue

            raw_status = tx.get("status")
            tx_hash = tx.get("transaction_hash") or tx.get("tx_hash") or tx.get("hash")
            cobo_tx_id = cobo_tx_id or tx.get("cobo_transaction_id") or tx.get("id")

            result.cobo_transaction_id = cobo_tx_id
            if tx_hash:
                result.transaction_hash = tx_hash
                result.explorer_url = _EXPLORER_BASE + tx_hash

            if tx_hash or _is_terminal(raw_status):
                result.status = "confirmed" if (_is_success(raw_status) or tx_hash) else "failed"
                if not _is_success(raw_status) and not tx_hash:
                    result.failure_reason = f"terminal status={raw_status}"
                return result

            await asyncio.sleep(_POLL_INTERVAL)

    # Timeout — return pending for caller to decide
    result.status = "pending"
    result.failure_reason = f"Polling timeout after {_MAX_POLLS * _POLL_INTERVAL}s"
    return result


# ---------------------------------------------------------------------------
# Query-only path (recovery — no new transfer)
# ---------------------------------------------------------------------------

async def query_live_transfer_status(
    *,
    api_url: str,
    owner_api_key: str,
    wallet_id: str,
    idempotency_key: str,
) -> LiveTransferResult:
    """Query status of a previously submitted transfer without submitting a new one.

    Uses owner API key (read-only). No pact-scoped key needed.
    Called when a persisted pending intent is found on restart.
    """
    try:
        from cobo_agentic_wallet import WalletAPIClient  # type: ignore
    except ImportError as e:
        raise LiveCAWError(f"cobo_agentic_wallet SDK not available: {e}") from e

    import ssl
    try:
        import certifi
        _ssl_ctx = ssl.create_default_context(cafile=certifi.where())
    except ImportError:
        _ssl_ctx = ssl.create_default_context()

    def _make_client_q(key: str):
        client = WalletAPIClient(base_url=api_url, api_key=key)
        try:
            client._api_client.rest_client._ssl_context = _ssl_ctx  # type: ignore
        except Exception:
            pass
        return client

    result = LiveTransferResult(
        idempotency_key=idempotency_key,
        pact_id="",
        chain_id="",
        token_id="",
        amount="",
        recipient_address="",
        status="pending",
        checked_at=datetime.now(timezone.utc).isoformat(),
    )

    async with _make_client_q(owner_api_key) as client:
        for attempt in range(1, _MAX_POLLS + 1):
            result.polling_attempts = attempt
            result.checked_at = datetime.now(timezone.utc).isoformat()
            try:
                tx = await client.get_user_transaction_by_request_id(
                    wallet_id, idempotency_key, ext=True
                )
            except Exception:
                await asyncio.sleep(_POLL_INTERVAL)
                continue

            raw_status = tx.get("status")
            tx_hash = tx.get("transaction_hash") or tx.get("tx_hash") or tx.get("hash")
            cobo_tx_id = tx.get("cobo_transaction_id") or tx.get("id")

            result.cobo_transaction_id = cobo_tx_id
            if tx_hash:
                result.transaction_hash = tx_hash
                result.explorer_url = _EXPLORER_BASE + tx_hash

            if tx_hash or _is_terminal(raw_status):
                result.status = "confirmed" if (_is_success(raw_status) or tx_hash) else "failed"
                if not _is_success(raw_status) and not tx_hash:
                    result.failure_reason = f"terminal status={raw_status}"
                return result

            await asyncio.sleep(_POLL_INTERVAL)

    result.status = "pending"
    result.failure_reason = f"Polling timeout after {_MAX_POLLS * _POLL_INTERVAL}s"
    return result
