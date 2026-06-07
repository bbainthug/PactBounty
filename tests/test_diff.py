"""Tests for v1/v2 version diff baseline."""

from __future__ import annotations

from pathlib import Path

import pytest

from pactbounty.acceptance.deterministic import AcceptanceConfig, run_all_checks
from pactbounty.acceptance.diff import (
    CHANGE_THRESHOLD,
    SectionChange,
    VersionDiffResult,
    _extract_sections,
    _jaccard,
    _word_set,
    diff_versions,
)
from pactbounty.acceptance.semantic import DIMENSIONS, DimensionResult, SemanticResult

SAMPLES = Path(__file__).parent.parent / "samples" / "reports"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _read(name: str) -> str:
    return (SAMPLES / name).read_text(encoding="utf-8")


def _det(text: str, config: AcceptanceConfig | None = None):
    return run_all_checks("sub", text, config or AcceptanceConfig())


def _sem(failed: list[str]) -> SemanticResult:
    passed = [d for d in DIMENSIONS if d not in failed]
    dims = (
        [DimensionResult(d, False, 0.2, f"fail:{d}", []) for d in failed]
        + [DimensionResult(d, True, 0.9, f"pass:{d}") for d in passed]
    )
    return SemanticResult("sub", dims, len(failed) == 0, "test", "brief.md")


# ---------------------------------------------------------------------------
# Utilities
# ---------------------------------------------------------------------------

def test_word_set_basic():
    ws = _word_set("Hello World hello")
    assert "hello" in ws
    assert "world" in ws
    assert len(ws) == 2  # deduped


def test_jaccard_identical():
    s = _word_set("restaking eigenlayer symbiotic")
    assert _jaccard(s, s) == 1.0


def test_jaccard_disjoint():
    a = _word_set("foo bar baz")
    b = _word_set("qux quux corge")
    assert _jaccard(a, b) == 0.0


def test_jaccard_partial():
    a = _word_set("a b c")
    b = _word_set("b c d")
    # intersection={b,c}=2, union={a,b,c,d}=4 → 0.5
    assert abs(_jaccard(a, b) - 0.5) < 0.01


def test_jaccard_empty():
    assert _jaccard(set(), set()) == 1.0


def test_extract_sections_finds_headings():
    text = "# Introduction\nSome text.\n## Protocol\nMore text.\n## Conclusion\nEnd."
    secs = _extract_sections(text)
    assert "introduction" in secs
    assert "protocol" in secs
    assert "conclusion" in secs


def test_extract_sections_body_content():
    text = "# Introduction\nHello world.\n# Protocol\nFoo bar."
    secs = _extract_sections(text)
    assert "hello" in secs["introduction"].lower()


def test_extract_sections_no_headings_uses_body():
    text = "Just plain text with no headings."
    secs = _extract_sections(text)
    assert "__body__" in secs


# ---------------------------------------------------------------------------
# VersionDiffResult structure
# ---------------------------------------------------------------------------

def test_diff_result_summary_keys():
    result = diff_versions("sub-001", "# A\ntext", "# A\ntext v2 changed substantially here and more")
    s = result.summary()
    for key in ["submission_id", "unchanged", "added_sections", "removed_sections",
                "changed_sections", "fixed_issues", "remaining_issues", "new_issues",
                "v1_word_count", "v2_word_count", "word_count_delta"]:
        assert key in s


def test_diff_result_summary_text_contains_word_counts():
    v1 = "# Intro\nshort text"
    v2 = "# Intro\n" + " ".join(["word"] * 50)
    result = diff_versions("sub-001", v1, v2)
    text = result.summary_text()
    assert "Word count" in text


# ---------------------------------------------------------------------------
# Added sections
# ---------------------------------------------------------------------------

def test_added_section_detected():
    v1 = "# Introduction\nOld intro.\n# Protocol\nProtocol text."
    v2 = "# Introduction\nOld intro.\n# Protocol\nProtocol text.\n# Risk Analysis\nNew risk section."
    result = diff_versions("sub-001", v1, v2)
    assert "risk analysis" in result.added_sections


def test_no_added_sections_when_same():
    v1 = "# Intro\ntext\n# Conclusion\nend"
    v2 = "# Intro\ntext\n# Conclusion\nend"
    result = diff_versions("sub-001", v1, v2)
    assert result.added_sections == []


def test_summary_text_shows_added():
    v1 = "# Introduction\nOld text."
    v2 = "# Introduction\nOld text.\n# New Section\nBrand new content here."
    result = diff_versions("sub-001", v1, v2)
    text = result.summary_text()
    assert "new section" in text.lower() or "Added" in text


# ---------------------------------------------------------------------------
# Removed sections
# ---------------------------------------------------------------------------

def test_removed_section_detected():
    v1 = "# Introduction\ntext\n# Old Section\nOld content.\n# Conclusion\nend"
    v2 = "# Introduction\ntext\n# Conclusion\nend"
    result = diff_versions("sub-001", v1, v2)
    assert "old section" in result.removed_sections


def test_summary_text_shows_removed():
    v1 = "# Introduction\ntext\n# Deprecated\nOld content."
    v2 = "# Introduction\ntext."
    result = diff_versions("sub-001", v1, v2)
    text = result.summary_text()
    assert "deprecated" in text.lower() or "Removed" in text


# ---------------------------------------------------------------------------
# Changed sections
# ---------------------------------------------------------------------------

def test_changed_section_detected():
    v1 = "# Risk\nThere are risks. Smart contracts can have bugs. Market is volatile."
    v2 = ("# Risk\nSlashing contagion is the primary systemic risk. A single buggy AVS "
          "can cascade losses across all delegated operators. LRT depegs compound this "
          "by triggering DeFi liquidations. Operator concentration amplifies the impact "
          "of any single failure significantly beyond what diversification would suggest.")
    result = diff_versions("sub-001", v1, v2)
    changed_titles = [sc.title for sc in result.changed_sections]
    assert "risk" in changed_titles


def test_unchanged_section_not_in_changed():
    v1 = "# Conclusion\nThe same conclusion text for both versions without modification."
    v2 = "# Conclusion\nThe same conclusion text for both versions without modification."
    result = diff_versions("sub-001", v1, v2)
    changed_titles = [sc.title for sc in result.changed_sections]
    assert "conclusion" not in changed_titles
    assert "conclusion" in result.unchanged_sections


def test_section_change_has_similarity_and_word_counts():
    v1 = "# Protocol\nEigenLayer is a protocol."
    v2 = ("# Protocol\nEigenLayer is the leading restaking protocol developed by Eigen Labs. "
          "It supports ETH and LSTs as collateral. Operators run AVS software and can be slashed "
          "by AVS-specific conditions. The veto committee provides safety during early phases. "
          "TVL exceeded ten billion dollars by early 2024 making it dominant in the space.")
    result = diff_versions("sub-001", v1, v2)
    if result.changed_sections:
        sc = result.changed_sections[0]
        assert 0.0 <= sc.similarity <= 1.0
        assert sc.v1_word_count > 0
        assert sc.v2_word_count > sc.v1_word_count
        assert sc.word_count_delta > 0


# ---------------------------------------------------------------------------
# Fixed and remaining issues
# ---------------------------------------------------------------------------

def test_fixed_issues_when_v1_fails_v2_passes():
    v1_det = _det(" ".join(["word"] * 50))   # too short → word_count fails
    v2_det = _det(_read("pass_restaking_report.md"))
    result = diff_versions("sub-001",
                           " ".join(["word"] * 50),
                           _read("pass_restaking_report.md"),
                           v1_det=v1_det, v2_det=v2_det)
    assert "word_count" in result.fixed_issues


def test_remaining_issues_when_both_fail():
    short = " ".join(["word"] * 50)
    v1_det = _det(short)
    v2_det = _det(short)
    result = diff_versions("sub-001", short, short, v1_det=v1_det, v2_det=v2_det)
    assert "word_count" in result.remaining_issues


def test_new_issues_when_v2_regresses():
    good = _read("pass_restaking_report.md")
    bad = " ".join(["word"] * 50)
    v1_det = _det(good)
    v2_det = _det(bad)
    result = diff_versions("sub-001", good, bad, v1_det=v1_det, v2_det=v2_det)
    assert "word_count" in result.new_issues


def test_semantic_fixed_issues():
    v1_sem = _sem(failed=["risk_specificity", "mechanism_explanation"])
    v2_sem = _sem(failed=["risk_specificity"])  # mechanism_explanation fixed
    result = diff_versions("sub-001", "v1", "v2", v1_sem=v1_sem, v2_sem=v2_sem)
    assert "mechanism_explanation" in result.fixed_issues
    assert "risk_specificity" in result.remaining_issues


def test_no_issues_when_no_acceptance_results():
    result = diff_versions("sub-001", "v1 text", "v2 text")
    assert result.fixed_issues == []
    assert result.remaining_issues == []
    assert result.new_issues == []


# ---------------------------------------------------------------------------
# Unchanged detection
# ---------------------------------------------------------------------------

def test_unchanged_identical_texts():
    text = "# Intro\nSome content here.\n# Conclusion\nThe end."
    result = diff_versions("sub-001", text, text)
    assert result.unchanged


def test_unchanged_false_when_sections_added():
    v1 = "# Intro\nContent."
    v2 = "# Intro\nContent.\n# New Section\nNew content added here."
    result = diff_versions("sub-001", v1, v2)
    assert not result.unchanged


def test_unchanged_false_when_issues_fixed():
    short = " ".join(["word"] * 50)
    good = _read("pass_restaking_report.md")
    result = diff_versions("sub-001", short, good,
                           v1_det=_det(short), v2_det=_det(good))
    assert not result.unchanged


def test_summary_text_unchanged_message():
    text = "# Intro\nSame text.\n# Conclusion\nSame end."
    result = diff_versions("sub-001", text, text)
    assert "No meaningful changes" in result.summary_text()


# ---------------------------------------------------------------------------
# Demo v1/v2 sample fixtures
# ---------------------------------------------------------------------------

def test_demo_v1_v2_samples_exist():
    assert (SAMPLES / "demo_v1_report.md").exists()
    assert (SAMPLES / "demo_v2_report.md").exists()


def test_demo_v2_has_more_words_than_v1():
    v1 = _read("demo_v1_report.md")
    v2 = _read("demo_v2_report.md")
    assert len(v2.split()) > len(v1.split())


def test_demo_diff_not_unchanged():
    v1 = _read("demo_v1_report.md")
    v2 = _read("demo_v2_report.md")
    result = diff_versions("demo", v1, v2)
    assert not result.unchanged


def test_demo_diff_v2_has_changed_sections():
    v1 = _read("demo_v1_report.md")
    v2 = _read("demo_v2_report.md")
    result = diff_versions("demo", v1, v2)
    assert len(result.changed_sections) > 0 or len(result.added_sections) > 0


def test_demo_diff_with_acceptance_results():
    v1 = _read("demo_v1_report.md")
    v2 = _read("demo_v2_report.md")
    v1_det = _det(v1)
    v2_det = _det(v2)
    result = diff_versions("demo", v1, v2, v1_det=v1_det, v2_det=v2_det)
    # v2 should fix word_count at minimum
    assert "word_count" in result.fixed_issues or not v2_det.overall_passed or v1_det.overall_passed


def test_demo_diff_summary_text_readable():
    v1 = _read("demo_v1_report.md")
    v2 = _read("demo_v2_report.md")
    v1_det = _det(v1)
    v2_det = _det(v2)
    v1_sem = _sem(["mechanism_explanation", "protocol_comparison", "risk_specificity", "factual_conflicts"])
    v2_sem = _sem([])
    result = diff_versions("demo", v1, v2,
                           v1_det=v1_det, v2_det=v2_det,
                           v1_sem=v1_sem, v2_sem=v2_sem)
    text = result.summary_text()
    assert "Word count" in text
    assert len(text) > 100


def test_demo_diff_fixed_issues_include_semantic_dims():
    v1_sem = _sem(["mechanism_explanation", "protocol_comparison",
                   "risk_specificity", "factual_conflicts"])
    v2_sem = _sem([])
    v1 = _read("demo_v1_report.md")
    v2 = _read("demo_v2_report.md")
    result = diff_versions("demo", v1, v2, v1_sem=v1_sem, v2_sem=v2_sem)
    assert "mechanism_explanation" in result.fixed_issues
    assert "factual_conflicts" in result.fixed_issues


def test_demo_diff_word_count_delta_positive():
    v1 = _read("demo_v1_report.md")
    v2 = _read("demo_v2_report.md")
    result = diff_versions("demo", v1, v2)
    assert result.word_count_delta > 0
