# PactBounty — Demo Samples

This directory contains fixed report samples used by the demo flow and test suite.
All samples are about restaking protocols (EigenLayer, Symbiotic, Karak) on Ethereum.

## Demo Chain Samples

These two samples drive the main demo (`scripts/demo.py` and `app.py`):

| File | Role | Words | Acceptance |
|------|------|-------|------------|
| `demo_v1_report.md` | First submission — intentionally fails | 154 | ❌ FAIL — too short, missing sections, factual errors |
| `demo_v2_report.md` | Revised submission — passes all checks | 865 | ✅ PASS — all 6 deterministic rules + 6 semantic dimensions |

**Why v1 fails:**
- Only 154 words (minimum 800)
- Missing required sections
- Contains factual errors: claims EigenLayer "removes ETH from consensus" (incorrect), supports "arbitrary ERC-20" (incorrect — that is Symbiotic), claims "Babylon wraps BTC" (incorrect)
- No references

**Why v2 passes:**
- 865 words of original analysis
- All required sections present
- Correct mechanism explanation (ETH not removed from consensus)
- Substantive protocol comparison (EigenLayer / Symbiotic / Karak)
- Concrete risk analysis (slashing contagion, LRT depeg, operator concentration, yield sustainability)
- 4 references with URLs

## Deterministic Test Fixtures

Each file triggers exactly one deterministic rule failure:

| File | Triggered Rule |
|------|---------------|
| `fail_too_short.md` | `word_count` (36 words) |
| `fail_missing_sections.md` | `required_sections` (no conclusion) |
| `fail_insufficient_protocols.md` | `protocol_coverage` (only 1 protocol) |
| `fail_has_placeholders.md` | `no_placeholders` (TODO / TBD / FIXME) |
| `fail_duplicate_stuffing.md` | `no_duplicate_stuffing` (>15% duplicate lines) |
| `pass_restaking_report.md` | All pass (806 words) |

## Semantic Test Fixtures

| File | Role |
|------|------|
| `semantic_pass_report.md` | All 6 semantic dimensions pass |
| `semantic_fail_report.md` | Multiple semantic failures + factual conflicts |

## Reference Material

`reference_docs/restaking_brief.md` — ground-truth facts used by the semantic checker:
- Restaking mechanics (AVS, slashing, ETH reuse)
- Protocol facts: EigenLayer, Symbiotic, Karak, Babylon
- Known conflicts to flag (e.g. "EigenLayer removes ETH from consensus" is incorrect)

## Notes

- All samples are synthetic demo content, not investment research
- No sensitive information in any sample file
- Samples are committed to the repository and used by CI tests
