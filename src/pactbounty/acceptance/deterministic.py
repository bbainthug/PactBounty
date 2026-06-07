"""Deterministic acceptance checks for Restaking research report submissions.

No LLM. No CAW. No external calls. Pure text analysis.

Each check returns a CheckResult with passed, rule_id, reason.
run_all_checks returns DeterministicResult with overall pass/fail.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Sequence


# ---------------------------------------------------------------------------
# Config (injectable for testing)
# ---------------------------------------------------------------------------

@dataclass
class AcceptanceConfig:
    min_word_count: int = 800
    required_sections: Sequence[str] = field(default_factory=lambda: [
        "introduction",
        "protocol",
        "risk",
        "conclusion",
    ])
    min_protocol_count: int = 2
    min_reference_count: int = 3
    max_duplicate_line_ratio: float = 0.15  # >15% duplicate lines = stuffing


DEFAULT_CONFIG = AcceptanceConfig()


# ---------------------------------------------------------------------------
# Result types
# ---------------------------------------------------------------------------

@dataclass
class CheckResult:
    rule_id: str
    passed: bool
    reason: str


@dataclass
class DeterministicResult:
    submission_id: str
    checks: list[CheckResult]
    overall_passed: bool

    @property
    def failed_checks(self) -> list[CheckResult]:
        return [c for c in self.checks if not c.passed]

    @property
    def passed_checks(self) -> list[CheckResult]:
        return [c for c in self.checks if c.passed]

    def summary(self) -> dict:
        return {
            "submission_id": self.submission_id,
            "overall_passed": self.overall_passed,
            "passed": [c.rule_id for c in self.passed_checks],
            "failed": [c.rule_id for c in self.failed_checks],
            "details": [{"rule_id": c.rule_id, "passed": c.passed, "reason": c.reason}
                        for c in self.checks],
        }


# ---------------------------------------------------------------------------
# Individual checks
# ---------------------------------------------------------------------------

def check_word_count(text: str, min_words: int) -> CheckResult:
    count = len(text.split())
    passed = count >= min_words
    return CheckResult(
        rule_id="word_count",
        passed=passed,
        reason=(
            f"Word count {count} meets minimum {min_words}."
            if passed
            else f"Word count {count} is below minimum {min_words}."
        ),
    )


def check_required_sections(text: str, required: Sequence[str]) -> CheckResult:
    lower = text.lower()
    missing = [s for s in required if s.lower() not in lower]
    passed = len(missing) == 0
    return CheckResult(
        rule_id="required_sections",
        passed=passed,
        reason=(
            f"All required sections found: {list(required)}."
            if passed
            else f"Missing sections: {missing}."
        ),
    )


# Known restaking protocols for coverage check
_KNOWN_PROTOCOLS = [
    "eigenlayer", "symbiotic", "karak", "babylon", "pell",
    "swell", "renzo", "etherfi", "ether.fi", "kelp", "mellow",
    "ethena", "restake", "liquid restaking",
]


def check_protocol_coverage(text: str, min_count: int) -> CheckResult:
    lower = text.lower()
    found = [p for p in _KNOWN_PROTOCOLS if p in lower]
    # deduplicate variants
    unique = list(dict.fromkeys(found))
    passed = len(unique) >= min_count
    return CheckResult(
        rule_id="protocol_coverage",
        passed=passed,
        reason=(
            f"Found {len(unique)} protocol(s): {unique}. Minimum {min_count} required."
            if passed
            else f"Only {len(unique)} protocol(s) found ({unique}); minimum {min_count} required."
        ),
    )


_REFERENCE_PATTERNS = [
    re.compile(r"\[\d+\]"),                   # [1], [12]
    re.compile(r"https?://\S+"),              # bare URLs
    re.compile(r"\bref\b|\breference\b|\bcitation\b|\bsource\b", re.I),
    re.compile(r"\(\w[\w\s,\.]+,\s*\d{4}\)"),  # (Author, 2024)
]


def check_references(text: str, min_count: int) -> CheckResult:
    matches: set[str] = set()
    for pattern in _REFERENCE_PATTERNS:
        for m in pattern.finditer(text):
            matches.add(m.group())
    passed = len(matches) >= min_count
    return CheckResult(
        rule_id="references",
        passed=passed,
        reason=(
            f"Found {len(matches)} reference indicator(s). Minimum {min_count} required."
            if passed
            else f"Only {len(matches)} reference indicator(s) found; minimum {min_count} required."
        ),
    )


_TODO_PATTERN = re.compile(
    r"(?:\b(?:TODO|FIXME|TBD|PLACEHOLDER|LOREM\s+IPSUM|INSERT\s+HERE|stub|placeholder)\b"
    r"|\[INSERT(?:\s+\w+)?\]|\[TBD\]|\[TODO\])",
    re.I,
)

# Detect truly empty sections: heading at level N followed only by blank lines
# then another heading at the SAME level (backreference \1 + negative lookahead (?!#)).
# Does NOT fire for subsections (## Foo -> ### Bar is valid structure, not empty).
_EMPTY_SECTION_PATTERN = re.compile(
    r"^(#{1,3}) [^\n]+\n(?:[ \t]*\n)+(?=\1(?!#)\s)",
    re.MULTILINE,
)


def check_no_placeholders(text: str) -> CheckResult:
    todo_matches = _TODO_PATTERN.findall(text)
    empty_sections = _EMPTY_SECTION_PATTERN.findall(text)
    issues = []
    if todo_matches:
        unique = list(dict.fromkeys(m.upper() for m in todo_matches))
        issues.append(f"placeholder tokens found: {unique}")
    if empty_sections:
        issues.append(f"{len(empty_sections)} empty section(s) detected")
    passed = len(issues) == 0
    return CheckResult(
        rule_id="no_placeholders",
        passed=passed,
        reason=(
            "No placeholder or empty section content detected."
            if passed
            else "Placeholder/empty content: " + "; ".join(issues) + "."
        ),
    )


def check_no_duplicate_stuffing(text: str, max_ratio: float) -> CheckResult:
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    if not lines:
        return CheckResult(
            rule_id="no_duplicate_stuffing",
            passed=False,
            reason="Document is empty.",
        )
    from collections import Counter
    counts = Counter(lines)
    duplicated = sum(v - 1 for v in counts.values() if v > 1)
    ratio = duplicated / len(lines)
    passed = ratio <= max_ratio
    return CheckResult(
        rule_id="no_duplicate_stuffing",
        passed=passed,
        reason=(
            f"Duplicate line ratio {ratio:.1%} is within limit {max_ratio:.0%}."
            if passed
            else f"Duplicate line ratio {ratio:.1%} exceeds limit {max_ratio:.0%} — possible stuffing."
        ),
    )


# ---------------------------------------------------------------------------
# Runner
# ---------------------------------------------------------------------------

def run_all_checks(
    submission_id: str,
    text: str,
    config: AcceptanceConfig = DEFAULT_CONFIG,
) -> DeterministicResult:
    checks = [
        check_word_count(text, config.min_word_count),
        check_required_sections(text, config.required_sections),
        check_protocol_coverage(text, config.min_protocol_count),
        check_references(text, config.min_reference_count),
        check_no_placeholders(text),
        check_no_duplicate_stuffing(text, config.max_duplicate_line_ratio),
    ]
    overall = all(c.passed for c in checks)
    return DeterministicResult(
        submission_id=submission_id,
        checks=checks,
        overall_passed=overall,
    )
