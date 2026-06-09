#!/usr/bin/env python3
"""Optional live LLM semantic smoke test.

Runs a single semantic check against the real OpenAI API to prove the LLM
integration works. Requires OPENAI_API_KEY in environment or .env.

Usage:
    # With key in .env:
    .venv/bin/python scripts/llm_smoke.py

    # Without key: prints skip notice and exits 0
    .venv/bin/python scripts/llm_smoke.py

Exit codes:
    0 — passed (or skipped because no key)
    1 — LLM returned unexpected result
    2 — network/API error

No CAW writes. No new Pact. No real transfer. API key never printed.
"""

import os
import sys
from pathlib import Path

# Load .env if present
try:
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).parent.parent / ".env")
except ImportError:
    pass

ROOT = Path(__file__).parent.parent
SAMPLES = ROOT / "samples" / "reports"
BRIEF = ROOT / "reference_docs" / "restaking_brief.md"


def _redact(key: str) -> str:
    if len(key) <= 8:
        return "***"
    return key[:4] + "..." + key[-4:]


def main() -> int:
    api_key = os.environ.get("OPENAI_API_KEY", "").strip()

    print()
    print("=" * 60)
    print("  PactBounty — Optional Live LLM Semantic Smoke")
    print("=" * 60)

    if not api_key:
        print()
        print("  OPENAI_API_KEY not set — skipping live LLM smoke.")
        print("  Demo runs fully offline without this key.")
        print("  To run live: set OPENAI_API_KEY in .env and retry.")
        print()
        print("  [SKIPPED — expected, not a failure]")
        print("=" * 60)
        return 0

    print(f"\n  API key present: {_redact(api_key)}")
    print("  Running single-dimension live LLM check on v2 pass sample...")

    try:
        from pactbounty.acceptance.semantic import SemanticChecker, SemanticConfig

        cfg = SemanticConfig(reference_brief_path=BRIEF)
        checker = SemanticChecker(config=cfg)

        text = (SAMPLES / "demo_v2_report.md").read_text(encoding="utf-8")

        # Run only one dimension to keep smoke fast and cheap
        from pactbounty.acceptance.semantic import DIMENSIONS, DimensionResult, SemanticResult
        brief_text = cfg.reference_brief_path.read_text(encoding="utf-8")
        result = checker._check_dimension("mechanism_explanation", text, brief_text)

        print(f"\n  Dimension   : mechanism_explanation")
        print(f"  Passed      : {result.passed}")
        print(f"  Score       : {result.score:.3f}")
        print(f"  Reason      : {result.reason[:120]}")
        print(f"  Model       : {cfg.model}")

        if not result.passed:
            print("\n  [WARN] mechanism_explanation did not pass on v2 sample.")
            print("  This may indicate LLM variability — check the reason above.")
            return 1

        print()
        print("  [LIVE LLM SMOKE PASSED]")
        print("  Note: AI acceptance is advisory, not final arbiter.")
        print("  API key was not printed in full.")
        print("=" * 60)
        return 0

    except Exception as e:
        # Network error, timeout, invalid key, etc.
        print(f"\n  [ERROR] {type(e).__name__}: {e}")
        print("  Live LLM smoke failed — demo offline path unaffected.")
        print("=" * 60)
        return 2


if __name__ == "__main__":
    sys.exit(main())
