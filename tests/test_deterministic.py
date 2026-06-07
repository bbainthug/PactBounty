"""Tests for deterministic acceptance checks."""

from pathlib import Path

import pytest

from pactbounty.acceptance.deterministic import (
    AcceptanceConfig,
    check_no_duplicate_stuffing,
    check_no_placeholders,
    check_protocol_coverage,
    check_references,
    check_required_sections,
    check_word_count,
    run_all_checks,
)

SAMPLES = Path(__file__).parent.parent / "samples" / "reports"


def _read(name: str) -> str:
    return (SAMPLES / name).read_text(encoding="utf-8")


# ---------------------------------------------------------------------------
# check_word_count
# ---------------------------------------------------------------------------

def test_word_count_passes():
    text = " ".join(["word"] * 800)
    r = check_word_count(text, 800)
    assert r.passed
    assert r.rule_id == "word_count"
    assert "800" in r.reason


def test_word_count_fails():
    text = " ".join(["word"] * 50)
    r = check_word_count(text, 800)
    assert not r.passed
    assert "below" in r.reason


def test_word_count_exact_boundary():
    text = " ".join(["word"] * 799)
    assert not check_word_count(text, 800).passed
    text = " ".join(["word"] * 800)
    assert check_word_count(text, 800).passed


# ---------------------------------------------------------------------------
# check_required_sections
# ---------------------------------------------------------------------------

def test_required_sections_passes():
    text = "# Introduction\nfoo\n# Protocol\nbar\n# Risk\nbaz\n# Conclusion\nqux"
    r = check_required_sections(text, ["introduction", "protocol", "risk", "conclusion"])
    assert r.passed


def test_required_sections_fails_missing():
    text = "# Introduction\nfoo\n# Protocol\nbar"
    r = check_required_sections(text, ["introduction", "protocol", "risk", "conclusion"])
    assert not r.passed
    assert "risk" in r.reason
    assert "conclusion" in r.reason


def test_required_sections_case_insensitive():
    text = "## INTRODUCTION\n## PROTOCOL\n## RISK\n## CONCLUSION"
    r = check_required_sections(text, ["introduction", "protocol", "risk", "conclusion"])
    assert r.passed


# ---------------------------------------------------------------------------
# check_protocol_coverage
# ---------------------------------------------------------------------------

def test_protocol_coverage_passes_two():
    text = "EigenLayer is a protocol. Symbiotic offers an alternative."
    r = check_protocol_coverage(text, 2)
    assert r.passed
    assert "eigenlayer" in r.reason.lower()


def test_protocol_coverage_fails_one():
    text = "EigenLayer is the only protocol discussed here."
    r = check_protocol_coverage(text, 2)
    assert not r.passed
    assert "minimum 2" in r.reason


def test_protocol_coverage_passes_many():
    text = "EigenLayer, Symbiotic, Karak, Babylon, Renzo, and EtherFi are all restaking protocols."
    r = check_protocol_coverage(text, 2)
    assert r.passed


# ---------------------------------------------------------------------------
# check_references
# ---------------------------------------------------------------------------

def test_references_passes_with_urls():
    text = "See [1] and https://docs.eigenlayer.xyz and (Smith, 2024) for details. source: whitepaper"
    r = check_references(text, 3)
    assert r.passed


def test_references_fails_no_markers():
    text = "Restaking is interesting. EigenLayer is a protocol. It has risks."
    r = check_references(text, 3)
    assert not r.passed
    assert "minimum 3" in r.reason


def test_references_passes_bracket_citations():
    text = "As shown in [1], [2], and [3], restaking protocols carry slashing risk."
    r = check_references(text, 3)
    assert r.passed


# ---------------------------------------------------------------------------
# check_no_placeholders
# ---------------------------------------------------------------------------

def test_no_placeholders_passes_clean():
    text = "EigenLayer is a restaking protocol with a robust architecture."
    r = check_no_placeholders(text)
    assert r.passed
    assert "No placeholder" in r.reason


def test_no_placeholders_fails_todo():
    text = "## Introduction\nTODO: write this section."
    r = check_no_placeholders(text)
    assert not r.passed
    assert "TODO" in r.reason


def test_no_placeholders_fails_tbd():
    text = "## Conclusion\nTBD: complete later."
    r = check_no_placeholders(text)
    assert not r.passed


def test_no_placeholders_fails_fixme():
    text = "FIXME: finish the risk section before submission."
    r = check_no_placeholders(text)
    assert not r.passed


def test_no_placeholders_fails_insert():
    text = "[INSERT] detailed analysis here."
    r = check_no_placeholders(text)
    assert not r.passed


# ---------------------------------------------------------------------------
# check_no_duplicate_stuffing
# ---------------------------------------------------------------------------

def test_no_duplicate_stuffing_passes_unique():
    lines = [f"Line {i}: unique content about restaking protocol {i}." for i in range(20)]
    r = check_no_duplicate_stuffing("\n".join(lines), 0.15)
    assert r.passed


def test_no_duplicate_stuffing_fails_heavy_repeats():
    line = "EigenLayer is a restaking protocol."
    text = "\n".join([line] * 20 + [f"Unique line {i}" for i in range(2)])
    r = check_no_duplicate_stuffing(text, 0.15)
    assert not r.passed
    assert "exceeds" in r.reason


def test_no_duplicate_stuffing_passes_small_repeats():
    lines = [f"Unique line {i}." for i in range(18)] + ["Repeated line."] * 2
    r = check_no_duplicate_stuffing("\n".join(lines), 0.15)
    assert r.passed


# ---------------------------------------------------------------------------
# run_all_checks — sample fixtures
# ---------------------------------------------------------------------------

def test_pass_sample_overall_passes():
    text = _read("pass_restaking_report.md")
    result = run_all_checks("pass-001", text)
    assert result.overall_passed, (
        f"Expected overall pass. Failed checks: "
        + str([(c.rule_id, c.reason) for c in result.failed_checks])
    )


def test_pass_sample_all_rules_pass():
    text = _read("pass_restaking_report.md")
    result = run_all_checks("pass-001", text)
    for check in result.checks:
        assert check.passed, f"Rule '{check.rule_id}' failed: {check.reason}"


def test_fail_too_short_overall_fails():
    text = _read("fail_too_short.md")
    result = run_all_checks("fail-short", text)
    assert not result.overall_passed


def test_fail_too_short_word_count_rule_triggered():
    text = _read("fail_too_short.md")
    result = run_all_checks("fail-short", text)
    wc = next(c for c in result.checks if c.rule_id == "word_count")
    assert not wc.passed
    assert "below" in wc.reason


def test_fail_insufficient_protocols_overall_fails():
    text = _read("fail_insufficient_protocols.md")
    result = run_all_checks("fail-proto", text, AcceptanceConfig(min_protocol_count=3))
    assert not result.overall_passed


def test_fail_insufficient_protocols_rule_triggered():
    text = _read("fail_insufficient_protocols.md")
    result = run_all_checks("fail-proto", text, AcceptanceConfig(min_protocol_count=3))
    pc = next(c for c in result.checks if c.rule_id == "protocol_coverage")
    assert not pc.passed


def test_fail_missing_sections_overall_fails():
    text = _read("fail_missing_sections.md")
    result = run_all_checks("fail-sec", text)
    assert not result.overall_passed


def test_fail_missing_sections_rule_triggered():
    text = _read("fail_missing_sections.md")
    result = run_all_checks("fail-sec", text)
    sec = next(c for c in result.checks if c.rule_id == "required_sections")
    assert not sec.passed
    assert "conclusion" in sec.reason.lower() or "introduction" in sec.reason.lower()


def test_fail_placeholders_overall_fails():
    text = _read("fail_has_placeholders.md")
    result = run_all_checks("fail-ph", text)
    assert not result.overall_passed


def test_fail_placeholders_rule_triggered():
    text = _read("fail_has_placeholders.md")
    result = run_all_checks("fail-ph", text)
    ph = next(c for c in result.checks if c.rule_id == "no_placeholders")
    assert not ph.passed
    assert "TODO" in ph.reason or "TBD" in ph.reason or "FIXME" in ph.reason


def test_fail_duplicate_stuffing_overall_fails():
    text = _read("fail_duplicate_stuffing.md")
    result = run_all_checks("fail-dup", text)
    assert not result.overall_passed


def test_fail_duplicate_stuffing_rule_triggered():
    text = _read("fail_duplicate_stuffing.md")
    result = run_all_checks("fail-dup", text)
    dup = next(c for c in result.checks if c.rule_id == "no_duplicate_stuffing")
    assert not dup.passed
    assert "exceeds" in dup.reason


# ---------------------------------------------------------------------------
# summary() output structure
# ---------------------------------------------------------------------------

def test_summary_contains_all_rule_ids():
    text = _read("pass_restaking_report.md")
    result = run_all_checks("pass-001", text)
    summary = result.summary()
    assert summary["overall_passed"] is True
    rule_ids = {d["rule_id"] for d in summary["details"]}
    expected = {
        "word_count", "required_sections", "protocol_coverage",
        "references", "no_placeholders", "no_duplicate_stuffing",
    }
    assert rule_ids == expected


def test_summary_includes_reason_for_each_check():
    text = _read("fail_too_short.md")
    result = run_all_checks("fail-short", text)
    for detail in result.summary()["details"]:
        assert detail["reason"], f"Empty reason for rule {detail['rule_id']}"


def test_overall_false_when_any_check_fails():
    text = _read("fail_too_short.md")
    result = run_all_checks("fail-short", text)
    assert not result.overall_passed
    assert len(result.failed_checks) > 0


def test_overall_true_only_when_all_pass():
    text = _read("pass_restaking_report.md")
    result = run_all_checks("pass-001", text)
    assert result.overall_passed
    assert len(result.failed_checks) == 0
