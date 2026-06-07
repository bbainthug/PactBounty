"""v1/v2 version diff analysis for PactBounty.

Compares two versions of a research report submission and produces a
VersionDiffResult with:
- added_sections: sections present in v2 but not v1
- removed_sections: sections present in v1 but not v2
- changed_sections: sections present in both but with substantial content change
- fixed_issues: acceptance failures from v1 that are now passing in v2
- remaining_issues: acceptance failures from v1 still failing in v2
- unchanged: True if no meaningful difference detected
- summary_text: human-readable diff summary for Demo

Diff strategy:
- Section detection: markdown headings (# / ## / ###)
- Change significance: Jaccard similarity on word sets; <0.8 = substantial change
- Issue resolution: compare DeterministicResult / SemanticResult across versions

No LLM. No CAW. No Pact. No transfer. No Streamlit.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Optional

from .deterministic import DeterministicResult
from .semantic import SemanticResult


# ---------------------------------------------------------------------------
# Section parsing
# ---------------------------------------------------------------------------

_HEADING_RE = re.compile(r"^(#{1,3})\s+(.+)", re.MULTILINE)


def _extract_sections(text: str) -> dict[str, str]:
    """Return {normalised_title: body_text} for each heading in the document."""
    headings = list(_HEADING_RE.finditer(text))
    sections: dict[str, str] = {}
    for i, m in enumerate(headings):
        title = m.group(2).strip().lower()
        start = m.end()
        end = headings[i + 1].start() if i + 1 < len(headings) else len(text)
        body = text[start:end].strip()
        sections[title] = body
    if not sections:
        sections["__body__"] = text.strip()
    return sections


def _word_set(text: str) -> set[str]:
    return set(re.findall(r"\b\w+\b", text.lower()))


def _jaccard(a: set[str], b: set[str]) -> float:
    if not a and not b:
        return 1.0
    union = a | b
    if not union:
        return 1.0
    return len(a & b) / len(union)


CHANGE_THRESHOLD = 0.8  # Jaccard below this = substantial change


# ---------------------------------------------------------------------------
# Result types
# ---------------------------------------------------------------------------

@dataclass
class SectionChange:
    title: str
    similarity: float
    v1_word_count: int
    v2_word_count: int
    word_count_delta: int


@dataclass
class VersionDiffResult:
    submission_id: str
    v1_label: str
    v2_label: str
    added_sections: list[str]
    removed_sections: list[str]
    changed_sections: list[SectionChange]
    unchanged_sections: list[str]
    fixed_issues: list[str]       # rule_id or dimension that moved pass in v2
    remaining_issues: list[str]   # rule_id or dimension still failing in v2
    new_issues: list[str]         # rule_id or dimension that regressed (pass→fail)
    unchanged: bool               # True if no meaningful diff detected
    v1_word_count: int
    v2_word_count: int
    word_count_delta: int

    def summary_text(self) -> str:
        lines = [
            f"Version Diff — {self.submission_id}  ({self.v1_label} → {self.v2_label})",
            "=" * 64,
            "",
            f"Word count:  {self.v1_word_count} → {self.v2_word_count}"
            f"  ({self.word_count_delta:+d})",
            "",
        ]

        if self.unchanged:
            lines += ["No meaningful changes detected between v1 and v2.", ""]
            return "\n".join(lines)

        if self.added_sections:
            lines.append(f"Added sections ({len(self.added_sections)}):")
            for s in self.added_sections:
                lines.append(f"  + {s}")
            lines.append("")

        if self.removed_sections:
            lines.append(f"Removed sections ({len(self.removed_sections)}):")
            for s in self.removed_sections:
                lines.append(f"  - {s}")
            lines.append("")

        if self.changed_sections:
            lines.append(f"Substantially changed sections ({len(self.changed_sections)}):")
            for sc in self.changed_sections:
                lines.append(
                    f"  ~ {sc.title}  "
                    f"(similarity {sc.similarity:.0%}, "
                    f"words {sc.v1_word_count}→{sc.v2_word_count})"
                )
            lines.append("")

        if self.fixed_issues:
            lines.append(f"Fixed issues ({len(self.fixed_issues)}):")
            for r in self.fixed_issues:
                lines.append(f"  ✓ {r}")
            lines.append("")

        if self.remaining_issues:
            lines.append(f"Remaining issues ({len(self.remaining_issues)}):")
            for r in self.remaining_issues:
                lines.append(f"  ✗ {r}")
            lines.append("")

        if self.new_issues:
            lines.append(f"New regressions ({len(self.new_issues)}):")
            for r in self.new_issues:
                lines.append(f"  ! {r}")
            lines.append("")

        return "\n".join(lines)

    def summary(self) -> dict:
        return {
            "submission_id": self.submission_id,
            "v1_label": self.v1_label,
            "v2_label": self.v2_label,
            "unchanged": self.unchanged,
            "v1_word_count": self.v1_word_count,
            "v2_word_count": self.v2_word_count,
            "word_count_delta": self.word_count_delta,
            "added_sections": self.added_sections,
            "removed_sections": self.removed_sections,
            "changed_sections": [
                {"title": sc.title, "similarity": sc.similarity,
                 "v1_word_count": sc.v1_word_count, "v2_word_count": sc.v2_word_count}
                for sc in self.changed_sections
            ],
            "unchanged_sections": self.unchanged_sections,
            "fixed_issues": self.fixed_issues,
            "remaining_issues": self.remaining_issues,
            "new_issues": self.new_issues,
        }


# ---------------------------------------------------------------------------
# Issue resolution helpers
# ---------------------------------------------------------------------------

def _det_failing_ids(result: Optional[DeterministicResult]) -> set[str]:
    if result is None:
        return set()
    return {c.rule_id for c in result.failed_checks}


def _sem_failing_ids(result: Optional[SemanticResult]) -> set[str]:
    if result is None:
        return set()
    return {d.dimension for d in result.failed_dimensions}


def _all_failing(
    det: Optional[DeterministicResult],
    sem: Optional[SemanticResult],
) -> set[str]:
    return _det_failing_ids(det) | _sem_failing_ids(sem)


# ---------------------------------------------------------------------------
# Main entry point
# ---------------------------------------------------------------------------

def diff_versions(
    submission_id: str,
    v1_text: str,
    v2_text: str,
    v1_label: str = "v1",
    v2_label: str = "v2",
    v1_det: Optional[DeterministicResult] = None,
    v1_sem: Optional[SemanticResult] = None,
    v2_det: Optional[DeterministicResult] = None,
    v2_sem: Optional[SemanticResult] = None,
) -> VersionDiffResult:
    """Compare v1 and v2 texts and acceptance results.

    Args:
        submission_id: Common identifier for the submission series.
        v1_text, v2_text: Full text of each version.
        v1_label, v2_label: Human-readable version labels.
        v1_det, v1_sem: Acceptance results for v1 (optional).
        v2_det, v2_sem: Acceptance results for v2 (optional).

    Returns:
        VersionDiffResult with structural diff and issue resolution.
    """
    v1_secs = _extract_sections(v1_text)
    v2_secs = _extract_sections(v2_text)

    v1_titles = set(v1_secs)
    v2_titles = set(v2_secs)

    added = sorted(v2_titles - v1_titles)
    removed = sorted(v1_titles - v2_titles)
    common = v1_titles & v2_titles

    changed: list[SectionChange] = []
    unchanged_secs: list[str] = []

    for title in sorted(common):
        w1 = _word_set(v1_secs[title])
        w2 = _word_set(v2_secs[title])
        sim = _jaccard(w1, w2)
        wc1 = len(v1_secs[title].split())
        wc2 = len(v2_secs[title].split())
        if sim < CHANGE_THRESHOLD:
            changed.append(SectionChange(
                title=title,
                similarity=round(sim, 3),
                v1_word_count=wc1,
                v2_word_count=wc2,
                word_count_delta=wc2 - wc1,
            ))
        else:
            unchanged_secs.append(title)

    # Word counts
    v1_wc = len(v1_text.split())
    v2_wc = len(v2_text.split())

    # Issue resolution
    v1_failing = _all_failing(v1_det, v1_sem)
    v2_failing = _all_failing(v2_det, v2_sem)

    fixed = sorted(v1_failing - v2_failing)
    remaining = sorted(v1_failing & v2_failing)
    new_issues = sorted(v2_failing - v1_failing)

    # Unchanged overall?
    no_structural_change = (not added and not removed and not changed)
    no_issue_change = (not fixed and not new_issues)
    word_delta = abs(v2_wc - v1_wc)
    is_unchanged = no_structural_change and no_issue_change and word_delta < 20

    return VersionDiffResult(
        submission_id=submission_id,
        v1_label=v1_label,
        v2_label=v2_label,
        added_sections=added,
        removed_sections=removed,
        changed_sections=changed,
        unchanged_sections=unchanged_secs,
        fixed_issues=fixed,
        remaining_issues=remaining,
        new_issues=new_issues,
        unchanged=is_unchanged,
        v1_word_count=v1_wc,
        v2_word_count=v2_wc,
        word_count_delta=v2_wc - v1_wc,
    )
