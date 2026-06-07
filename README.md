# PactBounty

AI-assisted bounty settlement workflow — AI x Web3 Agentic Builders Hackathon, Cobo track.

## Architecture

Architecture is frozen at `docs/architecture-v3.2.docx`. Do not modify that document.

## Current Status

| Phase | Status | Notes |
|-------|--------|-------|
| Phase 0 — CAW SDK verification | ✅ Complete | Evidence: `phase0/results/` |
| Phase 1 — Engineering skeleton & config baseline | ✅ Complete | `src/pactbounty/`, `pyproject.toml`, test suite |
| Phase 2+ — Bounty state machine & UI | 🔜 TBD | |

### Phase 0 Evidence

All Phase 0 verification artefacts are committed under `phase0/results/`:

- `read_only_smoke.json` — SDK read-only calls, wallet active, SETH balance 0.02
- `pact_approval_check.json` — Pact created and approved via mobile, status=active
- `positive_policy_transfer.json` — Policy-scoped transfer executed, cobo_tx confirmed
- `transaction_tracking_positive.json` — On-chain confirmation, tx hash on Sepolia
- `negative_policy_transfer.json` — Over-limit transfer denied (`TRANSFER_LIMIT_EXCEEDED`)
- `phase0_summary.json` / `phase0_summary.md` — Consolidated summary

## Setup

**Prerequisites:** Python 3.11+

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

Copy `.env.example` to `.env` and fill in your Cobo Agentic Wallet credentials:

```bash
cp .env.example .env
# then edit .env — never commit it
```

## Running Tests

```bash
.venv/bin/python -m pytest tests/ -v
```

All tests are offline — no CAW API calls, no transfers, no Pact operations.

## Security

- `.env` is git-ignored; never commit secrets
- API keys are redacted (`sk-t...alue`) in all result files and logs
- See `src/pactbounty/config.py` for the `redact_secret` / `safe_summary` pattern
