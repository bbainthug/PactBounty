"""Semantic acceptance checks for Restaking research report submissions.

Architecture
------------
- SemanticConfig: holds LLM endpoint config (from env) + reference brief path
- LLMClient (protocol): injectable; OpenAIClient for real calls, MockLLMClient for tests
- SemanticChecker: orchestrates per-dimension checks via LLM
- SemanticResult / DimensionResult: typed output matching deterministic.py style

Each dimension check produces a DimensionResult with:
  - dimension: str
  - passed: bool
  - score: float (0.0 – 1.0)
  - reason: str
  - evidence: list[str]  — quoted snippets from submission or reference brief

Offline / no-LLM path:
  - If OPENAI_API_KEY is absent, SemanticChecker raises LLMUnavailableError.
  - Tests catch this and either skip (integration) or use MockLLMClient directly.
  - MockLLMClient returns deterministic canned responses for unit testing.

No CAW. No Pact. No transfer. No Streamlit.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol, runtime_checkable

REFERENCE_BRIEF_PATH = Path(__file__).parent.parent.parent.parent / "reference_docs" / "restaking_brief.md"

# Dimensions evaluated by the semantic checker
DIMENSIONS = [
    "mechanism_explanation",
    "protocol_comparison",
    "risk_specificity",
    "task_brief_alignment",
    "reference_material_usage",
    "factual_conflicts",
]

PASSING_SCORE = 0.6  # minimum score per dimension to pass


# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------

@dataclass
class SemanticConfig:
    api_key: str = field(default_factory=lambda: (
        os.environ.get("DEEPSEEK_API_KEY", "")
        or os.environ.get("OPENAI_API_KEY", "")
    ))
    model: str = field(default_factory=lambda: (
        "deepseek-chat" if os.environ.get("DEEPSEEK_API_KEY", "").strip()
        else "gpt-4o-mini"
    ))
    api_base: str = field(default_factory=lambda: (
        os.environ.get("DEEPSEEK_API_BASE", "https://api.deepseek.com").rstrip("/")
        if os.environ.get("DEEPSEEK_API_KEY", "").strip()
        else "https://api.openai.com/v1"
    ))
    reference_brief_path: Path = field(default_factory=lambda: REFERENCE_BRIEF_PATH)
    max_tokens: int = 1200
    temperature: float = 0.0

    def has_api_key(self) -> bool:
        return bool(self.api_key.strip())

    def provider(self) -> str:
        """Return 'deepseek' or 'openai' based on which key is active."""
        if os.environ.get("DEEPSEEK_API_KEY", "").strip():
            return "deepseek"
        if os.environ.get("OPENAI_API_KEY", "").strip():
            return "openai"
        return "none"


# ---------------------------------------------------------------------------
# Result types
# ---------------------------------------------------------------------------

@dataclass
class DimensionResult:
    dimension: str
    passed: bool
    score: float
    reason: str
    evidence: list[str] = field(default_factory=list)


@dataclass
class SemanticResult:
    submission_id: str
    dimensions: list[DimensionResult]
    overall_passed: bool
    llm_model: str
    reference_brief_used: str

    @property
    def failed_dimensions(self) -> list[DimensionResult]:
        return [d for d in self.dimensions if not d.passed]

    @property
    def passed_dimensions(self) -> list[DimensionResult]:
        return [d for d in self.dimensions if d.passed]

    def summary(self) -> dict:
        return {
            "submission_id": self.submission_id,
            "overall_passed": self.overall_passed,
            "llm_model": self.llm_model,
            "reference_brief_used": self.reference_brief_used,
            "passed": [d.dimension for d in self.passed_dimensions],
            "failed": [d.dimension for d in self.failed_dimensions],
            "details": [
                {
                    "dimension": d.dimension,
                    "passed": d.passed,
                    "score": d.score,
                    "reason": d.reason,
                    "evidence": d.evidence,
                }
                for d in self.dimensions
            ],
        }


# ---------------------------------------------------------------------------
# LLM client protocol
# ---------------------------------------------------------------------------

class LLMUnavailableError(Exception):
    """Raised when LLM is not configured or unreachable."""


@runtime_checkable
class LLMClient(Protocol):
    def chat(self, system: str, user: str, max_tokens: int, temperature: float) -> str:
        ...


class OpenAIClient:
    """Thin httpx wrapper — avoids importing openai SDK."""

    def __init__(self, api_key: str, model: str, api_base: str) -> None:
        self._api_key = api_key
        self._model = model
        self._api_base = api_base.rstrip("/")

    def chat(self, system: str, user: str, max_tokens: int, temperature: float) -> str:
        import httpx  # lazy import — not needed in offline tests

        headers = {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": self._model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "max_tokens": max_tokens,
            "temperature": temperature,
            "response_format": {"type": "json_object"},
        }
        resp = httpx.post(
            f"{self._api_base}/chat/completions",
            headers=headers,
            json=payload,
            timeout=60,
        )
        resp.raise_for_status()
        return resp.json()["choices"][0]["message"]["content"]


# ---------------------------------------------------------------------------
# Prompt templates
# ---------------------------------------------------------------------------

_SYSTEM_PROMPT = """You are a rigorous academic reviewer evaluating a Restaking research report.
You have access to a reference brief containing ground-truth facts about restaking protocols.
You must evaluate the submission on a specific dimension and return a JSON object.

Return ONLY valid JSON in this exact schema:
{{
  "score": <float 0.0-1.0>,
  "passed": <bool>,
  "reason": <one to three sentences explaining the verdict>,
  "evidence": [<up to 3 quoted snippets from the submission or brief that support the verdict>]
}}

Rules:
- passed = true if score >= {passing_score}
- Be specific: cite actual text, not generic statements
- For factual_conflicts: score 1.0 means NO conflicts found (good); score 0.0 means clear conflicts
- Do not hallucinate quotes; only use text present in the submission or brief
- Do not reveal or log the api_key from the config
"""

_DIMENSION_PROMPTS = {
    "mechanism_explanation": """Evaluate whether the submission clearly explains the core restaking
mechanism: what restaking is, how ETH/LST collateral is reused, what AVS/additional services are,
and how slashing works in the restaking context. A passing submission must go beyond a one-sentence
definition and demonstrate genuine understanding of the mechanics.""",

    "protocol_comparison": """Evaluate whether the submission provides substantive comparison of at
least two restaking protocols (e.g. EigenLayer, Symbiotic, Karak, Babylon). 'Substantive' means
describing architectural differences, not just listing names. Generic statements like 'Protocol A
is better' without explanation do not count.""",

    "risk_specificity": """Evaluate whether the risk section covers concrete, specific risks rather
than generic statements. Passing examples: slashing contagion mechanism, LRT depeg cascade, operator
concentration, yield sustainability. Failing examples: 'there are risks', 'smart contracts can have
bugs', 'the market is volatile' without further elaboration.""",

    "task_brief_alignment": """Evaluate whether the submission addresses the four core questions from
the task brief: (1) restaking mechanism, (2) protocol differences, (3) specific risks, (4) market
state and trajectory. A passing submission addresses all four; a failing one misses one or more.""",

    "reference_material_usage": """Evaluate whether the submission demonstrates use of reference
material — either by citing the specific facts from the brief (TVL numbers, architectural details,
protocol-specific features) or by referencing external sources that align with the brief's ground
truth. A submission that makes only vague claims without any grounding in verifiable facts fails
this dimension.""",

    "factual_conflicts": """Check the submission for factual claims that CONFLICT with the reference
brief. Known incorrect claims include: restaking removes ETH from consensus; EigenLayer supports
arbitrary ERC-20 tokens (that is Symbiotic); Babylon wraps BTC; all protocols require ETH collateral;
there is no slashing risk on EigenLayer. Score 1.0 if NO conflicts are found; score 0.0 if clear
conflicts are present.""",
}


# ---------------------------------------------------------------------------
# SemanticChecker
# ---------------------------------------------------------------------------

class SemanticChecker:
    """Run semantic acceptance checks via an LLM client."""

    def __init__(self, config: SemanticConfig, client: LLMClient | None = None) -> None:
        self._config = config
        if client is not None:
            self._client = client
        elif config.has_api_key():
            self._client = OpenAIClient(
                api_key=config.api_key,
                model=config.model,
                api_base=config.api_base,
            )
        else:
            raise LLMUnavailableError(
                "OPENAI_API_KEY is not set. Provide it in .env or inject a mock client."
            )

    def _load_brief(self) -> str:
        path = self._config.reference_brief_path
        if not path.exists():
            raise FileNotFoundError(f"Reference brief not found: {path}")
        return path.read_text(encoding="utf-8")

    def _check_dimension(
        self,
        dimension: str,
        submission_text: str,
        brief_text: str,
    ) -> DimensionResult:
        system = _SYSTEM_PROMPT.format(passing_score=PASSING_SCORE)
        user = f"""## Reference Brief
{brief_text}

## Submission
{submission_text}

## Your Task
{_DIMENSION_PROMPTS[dimension]}

Dimension to evaluate: {dimension}
"""
        raw = self._client.chat(
            system=system,
            user=user,
            max_tokens=self._config.max_tokens,
            temperature=self._config.temperature,
        )
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            # Extract partial JSON if wrapped in markdown fences
            import re
            m = re.search(r"\{.*\}", raw, re.DOTALL)
            data = json.loads(m.group()) if m else {}

        score = float(data.get("score", 0.0))
        passed = bool(data.get("passed", score >= PASSING_SCORE))
        reason = str(data.get("reason", "No reason provided."))
        evidence = list(data.get("evidence", []))

        return DimensionResult(
            dimension=dimension,
            passed=passed,
            score=round(score, 3),
            reason=reason,
            evidence=evidence[:3],
        )

    def run(self, submission_id: str, submission_text: str) -> SemanticResult:
        brief = self._load_brief()
        results = [
            self._check_dimension(dim, submission_text, brief)
            for dim in DIMENSIONS
        ]
        overall = all(d.passed for d in results)
        return SemanticResult(
            submission_id=submission_id,
            dimensions=results,
            overall_passed=overall,
            llm_model=self._config.model,
            reference_brief_used=str(self._config.reference_brief_path),
        )
