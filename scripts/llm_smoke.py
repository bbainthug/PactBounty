#!/usr/bin/env python3
"""Optional live LLM semantic smoke test.

Supports DeepSeek and OpenAI. Priority: DeepSeek > OpenAI > skip.

Provider detection (in order):
  1. DEEPSEEK_API_KEY set → use DeepSeek (deepseek-chat, https://api.deepseek.com)
  2. OPENAI_API_KEY set   → use OpenAI (gpt-4o-mini)
  3. Neither set          → safe skip, exit 0

Usage:
    .venv/bin/python scripts/llm_smoke.py

Exit codes:
    0 — passed or skipped (no key)
    1 — LLM returned unexpected result
    2 — network/API error

No CAW writes. No new Pact. No real transfer. API key never printed.
Evidence saved to: phase0/results/llm_smoke_evidence.json (sanitized).
"""

import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

try:
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).parent.parent / ".env")
except ImportError:
    pass

ROOT = Path(__file__).parent.parent
SAMPLES = ROOT / "samples" / "reports"
BRIEF = ROOT / "reference_docs" / "restaking_brief.md"
EVIDENCE_FILE = ROOT / "phase0" / "results" / "llm_smoke_evidence.json"


def _redact(key: str) -> str:
    if len(key) <= 8:
        return "***"
    return key[:4] + "..." + key[-4:]


def _detect_provider() -> tuple[str, str, str, str]:
    """Return (provider, api_key, api_base, model). Empty provider = skip."""
    dk = os.environ.get("DEEPSEEK_API_KEY", "").strip()
    if dk:
        base = os.environ.get("DEEPSEEK_API_BASE", "https://api.deepseek.com").rstrip("/")
        model = os.environ.get("DEEPSEEK_MODEL", "deepseek-chat")
        return "deepseek", dk, base, model

    ok = os.environ.get("OPENAI_API_KEY", "").strip()
    if ok:
        base = os.environ.get("OPENAI_API_BASE", "https://api.openai.com/v1").rstrip("/")
        model = os.environ.get("OPENAI_MODEL", "gpt-4o-mini")
        return "openai", ok, base, model

    return "", "", "", ""


def main() -> int:
    print()
    print("=" * 60)
    print("  PactBounty — Optional Live LLM Semantic Smoke")
    print("=" * 60)

    provider, api_key, api_base, model = _detect_provider()

    if not provider:
        print()
        print("  No LLM API key found (DEEPSEEK_API_KEY or OPENAI_API_KEY).")
        print("  Demo runs fully offline without any key.")
        print("  To run live: set DEEPSEEK_API_KEY or OPENAI_API_KEY in .env")
        print()
        print("  [SKIPPED — expected, not a failure]")
        print("=" * 60)
        return 0

    print(f"\n  Provider    : {provider}")
    print(f"  Model       : {model}")
    print(f"  API base    : {api_base}")
    print(f"  API key     : {_redact(api_key)}")
    print("  Running single-dimension live LLM check on v2 pass sample...")

    try:
        from pactbounty.acceptance.semantic import SemanticChecker, SemanticConfig

        cfg = SemanticConfig(
            api_key=api_key,
            model=model,
            api_base=api_base,
            reference_brief_path=BRIEF,
        )
        checker = SemanticChecker(config=cfg)
        text = (SAMPLES / "demo_v2_report.md").read_text(encoding="utf-8")
        brief_text = cfg.reference_brief_path.read_text(encoding="utf-8")
        result = checker._check_dimension("mechanism_explanation", text, brief_text)

        print(f"\n  Dimension   : mechanism_explanation")
        print(f"  Passed      : {result.passed}")
        print(f"  Score       : {result.score:.3f}")
        print(f"  Reason      : {result.reason[:120]}")

        # Save sanitized evidence
        evidence = {
            "smoke_type": "live_llm_semantic_smoke",
            "provider": provider,
            "model": model,
            "api_base": api_base,
            "dimension": "mechanism_explanation",
            "passed": result.passed,
            "score": result.score,
            "reason": result.reason[:300],
            "ran_at": datetime.now(timezone.utc).isoformat(),
            "no_api_key": True,
        }
        EVIDENCE_FILE.parent.mkdir(exist_ok=True)
        EVIDENCE_FILE.write_text(json.dumps(evidence, indent=2), encoding="utf-8")
        print(f"\n  Evidence    : {EVIDENCE_FILE}")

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
        print(f"\n  [ERROR] {type(e).__name__}: {e}")
        print("  Live LLM smoke failed — demo offline path unaffected.")
        print("=" * 60)
        return 2


if __name__ == "__main__":
    sys.exit(main())
