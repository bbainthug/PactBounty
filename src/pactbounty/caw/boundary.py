"""CAW integration boundary for PactBounty.

This module is the single internal boundary through which all CAW-related
data enters the rest of the project. Three operating modes:

  REPLAY  — load Phase 0 evidence JSON files (default, always offline)
  STUB    — return in-memory test fixtures (for unit tests)
  LIVE    — call the real CAW SDK (requires API key; creates no writes in
            this module — only read operations are implemented here)

Rules:
- No new Pact creation.
- No new transfer.
- No CAW write operations of any kind.
- API key is never printed or saved to any output file.
- Missing or incomplete evidence raises BoundaryError, not silent pass.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Optional

_PHASE0_RESULTS = Path(__file__).parent.parent.parent.parent / "phase0" / "results"


# ---------------------------------------------------------------------------
# Mode and errors
# ---------------------------------------------------------------------------

class BoundaryMode(str, Enum):
    REPLAY = "replay"   # load from Phase 0 evidence files
    STUB   = "stub"     # in-memory fixtures (unit tests)
    LIVE   = "live"     # real CAW SDK (read-only)


class BoundaryError(Exception):
    """Raised when evidence is missing, incomplete, or in an unexpected state."""


# ---------------------------------------------------------------------------
# Evidence data classes
# ---------------------------------------------------------------------------

@dataclass
class WalletEvidence:
    wallet_uuid: str
    chain_id: str
    token_id: str
    address: Optional[str]
    balance: Optional[str]
    api_url: str
    smoke_overall: str         # "PASS" / "PARTIAL" / "FAIL"
    source: str = "replay"


@dataclass
class PactEvidence:
    pact_id: str
    approval_id: Optional[str]
    initial_status: str
    final_status: str          # expected: "active"
    source: str = "replay"


@dataclass
class TransferEvidence:
    request_id: str
    cobo_transaction_id: str
    wallet_uuid: str
    chain_id: str
    token_id: str
    amount: str
    dst_addr: str
    sdk_call_status: str       # expected: "ok"
    source: str = "replay"


@dataclass
class TrackingEvidence:
    request_id: str
    cobo_transaction_id: str
    wallet_uuid: str
    chain_id: str
    token_id: str
    amount: str
    tracking_status: str       # expected: "confirmed"
    transaction_hash: Optional[str]
    explorer_url: Optional[str]
    block_number: Optional[str]
    source: str = "replay"


@dataclass
class DenialEvidence:
    pact_id: str
    request_id: str
    amount_attempted: str
    policy_deny_limit: Optional[str]
    negative_test_passed: bool
    denial_code: Optional[str]
    linked_tx_status: Optional[str]
    source: str = "replay"


@dataclass
class PactRevokeEvidence:
    pact_id: str
    revoke_status: str         # "ok" / "requires_owner" / "error"
    post_revoke_pact_status: str
    source: str = "replay"


@dataclass
class CAWBoundarySummary:
    mode: BoundaryMode
    wallet: Optional[WalletEvidence]
    pact: Optional[PactEvidence]
    transfer: Optional[TransferEvidence]
    tracking: Optional[TrackingEvidence]
    denial: Optional[DenialEvidence]
    revoke: Optional[PactRevokeEvidence]
    phase0_conclusion: Optional[str]

    def as_dict(self) -> dict:
        def _fmt(obj) -> Optional[dict]:
            if obj is None:
                return None
            return {k: v for k, v in obj.__dict__.items() if k != "source"}

        return {
            "mode": self.mode.value,
            "phase0_conclusion": self.phase0_conclusion,
            "wallet": _fmt(self.wallet),
            "pact": _fmt(self.pact),
            "transfer": _fmt(self.transfer),
            "tracking": _fmt(self.tracking),
            "denial": _fmt(self.denial),
            "revoke": _fmt(self.revoke),
        }

    def status_lines(self) -> list[str]:
        lines = [f"CAW Boundary [{self.mode.value.upper()}]"]
        if self.phase0_conclusion:
            lines.append(f"  phase0_conclusion : {self.phase0_conclusion}")
        if self.wallet:
            lines.append(f"  wallet            : {self.wallet.wallet_uuid}  balance={self.wallet.balance}  smoke={self.wallet.smoke_overall}")
        if self.pact:
            lines.append(f"  pact              : {self.pact.pact_id}  final_status={self.pact.final_status}")
        if self.transfer:
            lines.append(f"  transfer          : {self.transfer.request_id}  status={self.transfer.sdk_call_status}  cobo_tx={self.transfer.cobo_transaction_id}")
        if self.tracking:
            lines.append(f"  tracking          : {self.tracking.tracking_status}  hash={self.tracking.transaction_hash}")
        if self.denial:
            lines.append(f"  denial            : passed={self.denial.negative_test_passed}  code={self.denial.denial_code}")
        if self.revoke:
            lines.append(f"  revoke            : {self.revoke.revoke_status}  post={self.revoke.post_revoke_pact_status}")
        return lines


# ---------------------------------------------------------------------------
# Loaders
# ---------------------------------------------------------------------------

def _load_json(path: Path) -> dict:
    if not path.exists():
        raise BoundaryError(f"Evidence file missing: {path}")
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception as e:
        raise BoundaryError(f"Cannot parse {path}: {e}") from e


def _require(d: dict, key: str, source: str) -> str:
    v = d.get(key)
    if not v:
        raise BoundaryError(f"Required field '{key}' missing or empty in {source}")
    return str(v)


def _load_wallet_evidence(results_dir: Path) -> WalletEvidence:
    d = _load_json(results_dir / "read_only_smoke.json")
    return WalletEvidence(
        wallet_uuid=_require(d, "wallet_uuid", "read_only_smoke.json"),
        chain_id=_require(d, "chain_id", "read_only_smoke.json"),
        token_id=_require(d, "token_id", "read_only_smoke.json"),
        address=d.get("address"),
        balance=str(d.get("balance") or ""),
        api_url=d.get("api_url", ""),
        smoke_overall=d.get("summary", {}).get("overall", "UNKNOWN"),
        source="replay",
    )


def _load_pact_evidence(results_dir: Path) -> PactEvidence:
    d = _load_json(results_dir / "pact_approval_check.json")
    return PactEvidence(
        pact_id=_require(d, "pact_id", "pact_approval_check.json"),
        approval_id=d.get("approval_id"),
        initial_status=d.get("initial_status", ""),
        final_status=_require(d, "final_status", "pact_approval_check.json"),
        source="replay",
    )


def _load_transfer_evidence(results_dir: Path) -> TransferEvidence:
    d = _load_json(results_dir / "positive_policy_transfer.json")
    return TransferEvidence(
        request_id=_require(d, "request_id", "positive_policy_transfer.json"),
        cobo_transaction_id=_require(d, "cobo_transaction_id", "positive_policy_transfer.json"),
        wallet_uuid=_require(d, "wallet_uuid", "positive_policy_transfer.json"),
        chain_id=_require(d, "chain_id", "positive_policy_transfer.json"),
        token_id=_require(d, "token_id", "positive_policy_transfer.json"),
        amount=_require(d, "amount", "positive_policy_transfer.json"),
        dst_addr=d.get("dst_addr", ""),
        sdk_call_status=_require(d, "sdk_call_status", "positive_policy_transfer.json"),
        source="replay",
    )


def _load_tracking_evidence(results_dir: Path) -> TrackingEvidence:
    d = _load_json(results_dir / "transaction_tracking_positive.json")
    return TrackingEvidence(
        request_id=_require(d, "request_id", "transaction_tracking_positive.json"),
        cobo_transaction_id=_require(d, "cobo_transaction_id", "transaction_tracking_positive.json"),
        wallet_uuid=_require(d, "wallet_uuid", "transaction_tracking_positive.json"),
        chain_id=_require(d, "chain_id", "transaction_tracking_positive.json"),
        token_id=_require(d, "token_id", "transaction_tracking_positive.json"),
        amount=d.get("amount", ""),
        tracking_status=_require(d, "tracking_status", "transaction_tracking_positive.json"),
        transaction_hash=d.get("transaction_hash"),
        explorer_url=d.get("explorer_url"),
        block_number=str(d.get("block_number") or ""),
        source="replay",
    )


def _load_denial_evidence(results_dir: Path) -> DenialEvidence:
    d = _load_json(results_dir / "negative_policy_transfer.json")
    return DenialEvidence(
        pact_id=_require(d, "pact_id", "negative_policy_transfer.json"),
        request_id=_require(d, "request_id", "negative_policy_transfer.json"),
        amount_attempted=_require(d, "amount_attempted", "negative_policy_transfer.json"),
        policy_deny_limit=d.get("policy_deny_limit"),
        negative_test_passed=bool(d.get("negative_test_passed", False)),
        denial_code=d.get("denial_code"),
        linked_tx_status=d.get("linked_tx_status"),
        source="replay",
    )


def _load_revoke_evidence(results_dir: Path) -> PactRevokeEvidence:
    d = _load_json(results_dir / "phase0_summary.json")
    revoke = d.get("pact_revoke", {})
    return PactRevokeEvidence(
        pact_id=_require(d, "pact_id", "phase0_summary.json"),
        revoke_status=revoke.get("status", "unknown"),
        post_revoke_pact_status=revoke.get("post_revoke_status", "unknown"),
        source="replay",
    )


# ---------------------------------------------------------------------------
# Stub fixtures (unit tests)
# ---------------------------------------------------------------------------

def _stub_summary() -> CAWBoundarySummary:
    return CAWBoundarySummary(
        mode=BoundaryMode.STUB,
        wallet=WalletEvidence(
            wallet_uuid="stub-wallet-uuid",
            chain_id="SETH",
            token_id="SETH",
            address="0xstub",
            balance="0.02",
            api_url="https://api.agenticwallet.cobo.com",
            smoke_overall="PASS",
            source="stub",
        ),
        pact=PactEvidence(
            pact_id="stub-pact-id",
            approval_id="stub-approval-id",
            initial_status="pending_approval",
            final_status="active",
            source="stub",
        ),
        transfer=TransferEvidence(
            request_id="stub-request-id",
            cobo_transaction_id="stub-cobo-tx-id",
            wallet_uuid="stub-wallet-uuid",
            chain_id="SETH",
            token_id="SETH",
            amount="0.001",
            dst_addr="0xstub_dst",
            sdk_call_status="ok",
            source="stub",
        ),
        tracking=TrackingEvidence(
            request_id="stub-request-id",
            cobo_transaction_id="stub-cobo-tx-id",
            wallet_uuid="stub-wallet-uuid",
            chain_id="SETH",
            token_id="SETH",
            amount="0.001",
            tracking_status="confirmed",
            transaction_hash="0xstubhash",
            explorer_url="https://sepolia.etherscan.io/tx/0xstubhash",
            block_number="999999",
            source="stub",
        ),
        denial=DenialEvidence(
            pact_id="stub-pact-id",
            request_id="stub-denial-request-id",
            amount_attempted="0.002",
            policy_deny_limit="0.001",
            negative_test_passed=True,
            denial_code="TRANSFER_LIMIT_EXCEEDED",
            linked_tx_status="Rejected",
            source="stub",
        ),
        revoke=PactRevokeEvidence(
            pact_id="stub-pact-id",
            revoke_status="requires_owner",
            post_revoke_pact_status="active",
            source="stub",
        ),
        phase0_conclusion="PASS",
    )


# ---------------------------------------------------------------------------
# Live mode (read-only CAW SDK)
# ---------------------------------------------------------------------------

async def _live_summary(api_key: str, api_url: str, wallet_id: str) -> CAWBoundarySummary:
    """Read-only live CAW query. Raises BoundaryError if SDK unavailable."""
    try:
        from cobo_agentic_wallet import WalletAPIClient  # type: ignore
    except ImportError as e:
        raise BoundaryError(f"cobo_agentic_wallet SDK not available: {e}") from e

    async with WalletAPIClient(base_url=api_url, api_key=api_key) as client:
        wallets = await client.list_wallets(limit=10)
        w = next((x for x in wallets if x.get("uuid") == wallet_id), {})
        addrs = await client.list_wallet_addresses(wallet_id)
        eth_addr = next(
            (a.get("address") for a in addrs if "SETH" in a.get("compatible_chains", [])),
            None,
        )
        balances = await client.list_balances(
            wallet_uuid=wallet_id, chain_id="SETH", token_id="SETH", limit=5
        )
        bal = str(balances[0].get("total") or balances[0].get("amount")) if balances else None

    wallet_ev = WalletEvidence(
        wallet_uuid=wallet_id,
        chain_id="SETH",
        token_id="SETH",
        address=eth_addr,
        balance=bal,
        api_url=api_url,
        smoke_overall="PASS" if w else "UNKNOWN",
        source="live",
    )
    return CAWBoundarySummary(
        mode=BoundaryMode.LIVE,
        wallet=wallet_ev,
        pact=None,
        transfer=None,
        tracking=None,
        denial=None,
        revoke=None,
        phase0_conclusion=None,
    )


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def load_boundary(
    mode: BoundaryMode = BoundaryMode.REPLAY,
    results_dir: Optional[Path] = None,
) -> CAWBoundarySummary:
    """Load the CAW integration boundary in the specified mode.

    Args:
        mode: REPLAY (default), STUB, or LIVE.
        results_dir: Path to Phase 0 results directory (REPLAY mode only).
                     Defaults to phase0/results/ in the project root.

    Returns:
        CAWBoundarySummary with all available evidence.

    Raises:
        BoundaryError: If evidence is missing, incomplete, or state unexpected.
    """
    if mode == BoundaryMode.STUB:
        return _stub_summary()

    if mode == BoundaryMode.LIVE:
        raise BoundaryError(
            "LIVE mode requires async context. Use load_boundary_live() instead."
        )

    # REPLAY mode
    rdir = results_dir or _PHASE0_RESULTS
    summary_raw = _load_json(rdir / "phase0_summary.json")

    wallet = _load_wallet_evidence(rdir)
    pact = _load_pact_evidence(rdir)
    transfer = _load_transfer_evidence(rdir)
    tracking = _load_tracking_evidence(rdir)
    denial = _load_denial_evidence(rdir)
    revoke = _load_revoke_evidence(rdir)

    return CAWBoundarySummary(
        mode=BoundaryMode.REPLAY,
        wallet=wallet,
        pact=pact,
        transfer=transfer,
        tracking=tracking,
        denial=denial,
        revoke=revoke,
        phase0_conclusion=summary_raw.get("phase0_conclusion"),
    )
