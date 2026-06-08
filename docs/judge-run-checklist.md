# PactBounty — Judge Run Checklist

> Follow these steps to verify PactBounty from scratch.
> No CAW API key required. No OpenAI key required. Fully offline.

---

## Prerequisites

- Python 3.11+
- macOS / Linux (zsh or bash)
- ~2 minutes

---

## Step 1 — Install Dependencies

```bash
cd /path/to/PactBounty
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

**Expected:** No errors. `pactbounty` package installed.

---

## Step 2 — Run Full Test Suite

```bash
.venv/bin/python -m pytest tests/ -v
```

**Expected output:**
```
430 passed, 2 skipped
```

The 2 skipped tests are OpenAI integration tests that require an API key. All 430 other tests run offline.

**What's covered:**
- Phase 0 evidence integrity (7 JSON files present and valid)
- Data models and state machine transitions
- Deterministic acceptance engine (6 rules)
- Semantic acceptance engine (6 dimensions, mock LLM)
- Feedback generation (12 failure modes)
- v1/v2 diff engine
- Comprehensive acceptance report
- CAW boundary (REPLAY/STUB modes)
- Policy gate (8 checks)
- Settlement idempotency (cross-session via stored receipt)
- Phase 0 replay verification
- End-to-end orchestration flow
- Payment proposal generation
- Settlement flow with policy re-check
- Streamlit/CLI launch smoke (subprocess run, no API key in output, no fake Etherscan URL)

---

## Step 3 — Run CLI Demo

```bash
.venv/bin/python scripts/demo.py
```

**Expected output (key lines):**
```
v1 acceptance  : FAIL
v2 acceptance  : PASS
Flow state     : awaiting_human_approval
Settlement     : confirmed
Receipt        : present
Audit events   : 15
Explorer URL   : [local simulation — not a real on-chain tx]
[DEMO COMPLETE]
No real CAW writes | No new Pact | No real transfer | No API key printed
```

**Exit code:** 0

---

## Step 4 — Run Streamlit Demo

```bash
.venv/bin/streamlit run app.py
```

Open **http://localhost:8501** in a browser.

**Five pages to verify:**

| Page | What to check |
|------|---------------|
| 1. Create Task | Task details shown; click "Run Full Demo Flow" |
| 2. Submit Deliverable | v1 FAIL (154w) + 6 feedback items; v2 PASS (865w) + diff |
| 3. Acceptance Report | Full report text; step log with ✅/❌ markers |
| 4. Policy & Approval | 8 policy checks all ✅; click "Confirm Payment" |
| 5. Receipt & Audit | Local simulation receipt labeled; Phase 0 real tx hash shown separately; 15 audit events |

**Key things to verify on page 5:**
- Receipt tx hash starts with `0xdemo-` and is labeled "local simulation"
- Phase 0 real tx hash is `0xb684d10629d78b413c7eeeb79f1661dd9ab6504c1567a07e068bbdad08abf9fe`
- The distinction note reads: "Phase 0 tx hash above is a real Sepolia testnet transaction. The receipt above is a local simulation..."

---

## Step 5 — Verify Phase 0 Real CAW Evidence

These files contain real on-chain evidence from CAW integration testing (read-only, not re-executed):

```
phase0/results/read_only_smoke.json          — wallet active, SETH balance
phase0/results/pact_approval_check.json      — real pact approved via mobile app
phase0/results/positive_policy_transfer.json — real SETH transfer through CAW policy
phase0/results/transaction_tracking_positive.json — real tx hash, block 11007701
phase0/results/negative_policy_transfer.json — policy denial (TRANSFER_LIMIT_EXCEEDED)
phase0/results/phase0_summary.json           — summary of all 5 steps
phase0/results/phase0_summary.md             — human-readable summary
```

Real tx hash: `0xb684d10629d78b413c7eeeb79f1661dd9ab6504c1567a07e068bbdad08abf9fe`
Sepolia Etherscan: https://sepolia.etherscan.io/tx/0xb684d10629d78b413c7eeeb79f1661dd9ab6504c1567a07e068bbdad08abf9fe

---

## What You Will NOT See

- No API key printed in any output (`caw_` tokens never appear)
- No real Etherscan URL in the demo receipt (only in Phase 0 real evidence section)
- No automatic payment without human confirmation
- No new Pact created
- No real transfer executed

---

## If Something Fails

| Symptom | Fix |
|---------|-----|
| `ModuleNotFoundError: pactbounty` | Run `pip install -e ".[dev]"` |
| Streamlit not found | Run `pip install -e ".[dev]"` |
| Port 8501 in use | `pkill -f streamlit` then retry |
| 2 tests skipped | Normal — those require `OPENAI_API_KEY` |
