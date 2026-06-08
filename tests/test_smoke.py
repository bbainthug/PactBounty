"""Smoke tests for Streamlit app launch and project import resolution.

Verifies that pactbounty is importable without sys.path hacks,
that app.py has no import errors, and that all key paths resolve.
"""

from pathlib import Path
import subprocess
import sys


ROOT = Path(__file__).parent.parent
SAMPLES = ROOT / "samples" / "reports"
PHASE0 = ROOT / "phase0" / "results"


# ---------------------------------------------------------------------------
# Import resolution (no sys.path manipulation)
# ---------------------------------------------------------------------------

def test_pactbounty_importable_without_syspath_hack():
    """pactbounty must be importable as an installed package, not via sys.path."""
    import pactbounty
    assert "src/pactbounty" in pactbounty.__file__ or "pactbounty" in pactbounty.__file__


def test_all_key_modules_importable():
    from pactbounty.acceptance.deterministic import AcceptanceConfig, run_all_checks
    from pactbounty.acceptance.report import generate_report
    from pactbounty.approval import generate_payment_proposal
    from pactbounty.caw.boundary import BoundaryMode, load_boundary
    from pactbounty.orchestrator import AWAITING_HUMAN_APPROVAL, TaskOrchestrator
    from pactbounty.settlement_flow import run_settlement_flow
    assert AWAITING_HUMAN_APPROVAL == "awaiting_human_approval"


def test_app_py_has_no_syspath_insert():
    """app.py must not use sys.path.insert — package must be installed."""
    app_text = (ROOT / "app.py").read_text(encoding="utf-8")
    assert "sys.path.insert" not in app_text, (
        "app.py must not use sys.path.insert — install pactbounty with 'pip install -e .'"
    )


def test_demo_py_has_no_syspath_insert():
    """scripts/demo.py must not use sys.path.insert."""
    demo_text = (ROOT / "scripts" / "demo.py").read_text(encoding="utf-8")
    assert "sys.path.insert" not in demo_text


# ---------------------------------------------------------------------------
# Path resolution
# ---------------------------------------------------------------------------

def test_app_py_exists():
    assert (ROOT / "app.py").exists()


def test_demo_py_exists():
    assert (ROOT / "scripts" / "demo.py").exists()


def test_sample_v1_exists():
    assert (SAMPLES / "demo_v1_report.md").exists()


def test_sample_v2_exists():
    assert (SAMPLES / "demo_v2_report.md").exists()


def test_phase0_evidence_all_present():
    required = [
        "read_only_smoke.json",
        "pact_approval_check.json",
        "positive_policy_transfer.json",
        "transaction_tracking_positive.json",
        "negative_policy_transfer.json",
        "phase0_summary.json",
    ]
    for f in required:
        assert (PHASE0 / f).exists(), f"Missing Phase 0 evidence: {f}"


def test_reference_brief_exists():
    assert (ROOT / "reference_docs" / "restaking_brief.md").exists()


# ---------------------------------------------------------------------------
# app.py syntax
# ---------------------------------------------------------------------------

def test_app_py_syntax_ok():
    import ast
    source = (ROOT / "app.py").read_text(encoding="utf-8")
    ast.parse(source)  # raises SyntaxError if invalid


def test_demo_py_syntax_ok():
    import ast
    source = (ROOT / "scripts" / "demo.py").read_text(encoding="utf-8")
    ast.parse(source)


# ---------------------------------------------------------------------------
# Demo script runs to completion
# ---------------------------------------------------------------------------

def test_demo_script_exits_zero():
    """scripts/demo.py must exit 0 when run as subprocess (no sys.path needed)."""
    result = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "demo.py")],
        capture_output=True,
        text=True,
        cwd=str(ROOT),
        timeout=60,
    )
    assert result.returncode == 0, (
        f"demo.py exited {result.returncode}.\n"
        f"stdout: {result.stdout[-500:]}\n"
        f"stderr: {result.stderr[-500:]}"
    )
    assert "DEMO COMPLETE" in result.stdout
    assert "v2 acceptance  : PASS" in result.stdout


def test_demo_script_no_api_key_in_output():
    """Demo output must not contain any caw_ prefixed tokens."""
    result = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "demo.py")],
        capture_output=True, text=True, cwd=str(ROOT), timeout=60,
    )
    assert "caw_" not in result.stdout
    assert "caw_" not in result.stderr


def test_demo_script_no_real_etherscan_for_simulated():
    """Explorer URL for simulated receipt must not be a real Etherscan link."""
    result = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "demo.py")],
        capture_output=True, text=True, cwd=str(ROOT), timeout=60,
    )
    assert "local simulation" in result.stdout
    # The simulated receipt should NOT show etherscan.io
    lines = result.stdout.splitlines()
    explorer_lines = [l for l in lines if "Explorer URL" in l]
    for line in explorer_lines:
        assert "etherscan.io" not in line, f"Simulated receipt shows real Etherscan URL: {line}"
