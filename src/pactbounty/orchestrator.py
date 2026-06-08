"""Task flow orchestrator for PactBounty.

Runs the fixed local flow:
  draft → open → in_review (submit v1) → acceptance fails → feedback →
  in_review (submit v2) → acceptance passes → accepted → awaiting_human_approval

State is persisted to TaskStore. All acceptance uses real local checks.
No real CAW writes. No Pact creation. No transfer. No Streamlit.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from .acceptance.deterministic import AcceptanceConfig, run_all_checks
from .acceptance.diff import diff_versions
from .acceptance.feedback import generate_feedback
from .acceptance.report import AcceptanceReport, generate_report
from .acceptance.semantic import SemanticResult
from .caw.boundary import BoundaryMode, CAWBoundarySummary, load_boundary
from .models import (
    AuditEvent,
    BountyStatus,
    BountyTask,
    Submission,
)
from .store import TaskStore


# ---------------------------------------------------------------------------
# Flow states (extends BountyStatus with a local gate state)
# ---------------------------------------------------------------------------

AWAITING_HUMAN_APPROVAL = "awaiting_human_approval"


# ---------------------------------------------------------------------------
# Result type
# ---------------------------------------------------------------------------

@dataclass
class FlowStep:
    step_name: str
    status: str         # "ok" / "blocked" / "fail"
    detail: str


@dataclass
class OrchestrationResult:
    task_id: str
    final_state: str
    steps: list[FlowStep] = field(default_factory=list)
    v1_report: Optional[AcceptanceReport] = None
    v2_report: Optional[AcceptanceReport] = None
    diff_summary: Optional[dict] = None
    error: Optional[str] = None

    def summary(self) -> dict:
        return {
            "task_id": self.task_id,
            "final_state": self.final_state,
            "error": self.error,
            "steps": [{"step": s.step_name, "status": s.status, "detail": s.detail}
                      for s in self.steps],
            "v1_passed": self.v1_report.overall_passed if self.v1_report else None,
            "v2_passed": self.v2_report.overall_passed if self.v2_report else None,
        }


# ---------------------------------------------------------------------------
# Orchestrator
# ---------------------------------------------------------------------------

class TaskOrchestrator:
    """Runs the fixed PactBounty task flow entirely offline.

    No real CAW writes. No Pact creation. No transfer.
    """

    def __init__(
        self,
        store: TaskStore,
        det_config: Optional[AcceptanceConfig] = None,
        boundary: Optional[CAWBoundarySummary] = None,
    ) -> None:
        self._store = store
        self._det_config = det_config or AcceptanceConfig()
        self._boundary = boundary

    # ── Public entry point ────────────────────────────────────────────────

    def run(
        self,
        task: BountyTask,
        v1_text: str,
        v2_text: str,
        registered_recipient: str,
        v1_sem: Optional[SemanticResult] = None,
        v2_sem: Optional[SemanticResult] = None,
    ) -> OrchestrationResult:
        """Run the full fixed flow for one task.

        Args:
            task: BountyTask (must be in DRAFT status when passed in).
            v1_text: Full text of the first submission.
            v2_text: Full text of the revised submission.
            registered_recipient: Recipient address registered with the task.
            v1_sem: Optional pre-computed semantic result for v1.
            v2_sem: Optional pre-computed semantic result for v2.

        Returns:
            OrchestrationResult with final_state and per-step log.
        """
        result = OrchestrationResult(task_id=task.task_id, final_state="error")

        try:
            # Step 1: Create task (DRAFT → OPEN)
            self._create_task(task, result)

            # Step 2: Open task
            task = self._transition(task, BountyStatus.OPEN, "open_task", result)

            # Step 3: Submit v1 → IN_REVIEW
            task = self._transition(task, BountyStatus.IN_REVIEW, "submit_v1", result)
            self._save_submission(task.task_id, 1, v1_text, result)

            # Step 4: Run acceptance on v1
            v1_report = self._run_acceptance(task.task_id, 1, v1_text, v1_sem, result)
            result.v1_report = v1_report

            # Step 5: v1 must fail (guard)
            if v1_report.overall_passed:
                result.steps.append(FlowStep(
                    "v1_must_fail", "blocked",
                    "v1 unexpectedly passed — flow requires v1 to fail to demonstrate feedback loop."
                ))
                result.final_state = "v1_unexpectedly_passed"
                return result
            result.steps.append(FlowStep("v1_acceptance", "ok",
                                          f"v1 failed as expected — generating feedback."))

            # Step 6: Generate feedback
            self._generate_feedback(task.task_id, v1_report, v1_text, result)

            # Step 7: Transition back to OPEN for resubmission
            task = self._transition(task, BountyStatus.OPEN, "reopen_for_v2", result)

            # Step 8: Submit v2 → IN_REVIEW
            task = self._transition(task, BountyStatus.IN_REVIEW, "submit_v2", result)
            self._save_submission(task.task_id, 2, v2_text, result)

            # Step 9: Run acceptance on v2
            v2_report = self._run_acceptance(task.task_id, 2, v2_text, v2_sem, result,
                                              prior_text=v1_text,
                                              v1_report=v1_report)
            result.v2_report = v2_report

            # Step 10: v2 must pass
            if not v2_report.overall_passed:
                result.steps.append(FlowStep(
                    "v2_acceptance", "fail",
                    f"v2 failed acceptance. Remaining issues: "
                    + str([c.rule_id for c in v2_report.deterministic.failed_checks])
                ))
                # Allow partial flow — return with current state
                result.final_state = "v2_failed"
                self._audit(task.task_id, "v2_acceptance_failed", {})
                return result

            result.steps.append(FlowStep("v2_acceptance", "ok", "v2 passed all acceptance checks."))

            # Step 11: ACCEPTED
            task = self._transition(task, BountyStatus.ACCEPTED, "v2_accepted", result)

            # Step 12: Diff v1 vs v2
            diff = diff_versions(
                task.task_id, v1_text, v2_text,
                v1_label="v1", v2_label="v2",
                v1_det=v1_report.deterministic,
                v2_det=v2_report.deterministic,
                v1_sem=v1_sem, v2_sem=v2_sem,
            )
            result.diff_summary = diff.summary()
            result.steps.append(FlowStep("diff_analysis", "ok",
                                          f"word_count_delta={diff.word_count_delta} "
                                          f"fixed={diff.fixed_issues}"))
            self._audit(task.task_id, "diff_computed", {"fixed_issues": diff.fixed_issues})

            # Step 13: Gate — awaiting human approval (do NOT settle)
            self._audit(task.task_id, "awaiting_human_approval", {
                "registered_recipient": registered_recipient,
                "amount": task.amount,
                "chain_id": task.chain_id,
                "token_id": task.token_id,
            })
            result.steps.append(FlowStep(
                "awaiting_human_approval", "ok",
                f"Flow halted at human approval gate. "
                f"No settlement created. No transfer initiated."
            ))
            result.final_state = AWAITING_HUMAN_APPROVAL

        except Exception as exc:
            result.error = str(exc)
            result.final_state = "error"
            result.steps.append(FlowStep("error", "fail", str(exc)))

        return result

    # ── Private helpers ───────────────────────────────────────────────────

    def _create_task(self, task: BountyTask, result: OrchestrationResult) -> None:
        self._store.create_task(task)
        self._audit(task.task_id, "task_created", {"title": task.title, "amount": task.amount})
        result.steps.append(FlowStep("create_task", "ok",
                                      f"Task '{task.task_id}' created (DRAFT)."))

    def _transition(
        self,
        task: BountyTask,
        new_status: BountyStatus,
        step_name: str,
        result: OrchestrationResult,
    ) -> BountyTask:
        updated = self._store.update_status(task.task_id, new_status)
        self._audit(task.task_id, f"status_{new_status.value}",
                    {"from": task.status.value, "to": new_status.value})
        result.steps.append(FlowStep(step_name, "ok",
                                      f"{task.status.value} → {new_status.value}"))
        return updated

    def _save_submission(
        self, task_id: str, version: int, text: str, result: OrchestrationResult
    ) -> None:
        sub = Submission(
            submission_id=f"{task_id}-v{version}",
            task_id=task_id,
            version=version,
            submitter="submitter",
            content=text,
            submitted_at=datetime.now(timezone.utc),
        )
        self._store.save_submission(sub)
        self._audit(task_id, f"submission_v{version}_saved",
                    {"version": version, "word_count": len(text.split())})
        result.steps.append(FlowStep(f"save_v{version}", "ok",
                                      f"v{version} saved ({len(text.split())} words)."))

    def _run_acceptance(
        self,
        task_id: str,
        version: int,
        text: str,
        sem: Optional[SemanticResult],
        result: OrchestrationResult,
        prior_text: Optional[str] = None,
        v1_report: Optional[AcceptanceReport] = None,
    ) -> AcceptanceReport:
        report = generate_report(
            submission_id=f"{task_id}-v{version}",
            version_label=f"v{version}",
            text=text,
            det_config=self._det_config,
            semantic_result=sem,
            prior_text=prior_text,
            prior_det=v1_report.deterministic if v1_report else None,
            prior_sem=v1_report.semantic if v1_report else None,
        )
        self._audit(task_id, f"acceptance_v{version}",
                    {"overall_passed": report.overall_passed,
                     "failed": [c.rule_id for c in report.deterministic.failed_checks]})
        result.steps.append(FlowStep(
            f"acceptance_v{version}",
            "ok" if report.overall_passed else "fail",
            f"v{version} overall_passed={report.overall_passed}",
        ))
        return report

    def _generate_feedback(
        self,
        task_id: str,
        v1_report: AcceptanceReport,
        v1_text: str,
        result: OrchestrationResult,
    ) -> None:
        feedback = generate_feedback(
            submission_id=f"{task_id}-v1",
            submission_text=v1_text,
            deterministic_result=v1_report.deterministic,
            semantic_result=v1_report.semantic,
        )
        self._audit(task_id, "feedback_generated",
                    {"item_count": len(feedback.items),
                     "rules": [i.rule_or_dimension for i in feedback.items]})
        result.steps.append(FlowStep(
            "feedback_generated", "ok",
            f"{len(feedback.items)} feedback item(s) generated."
        ))

    def _audit(self, task_id: str, event_type: str, detail: dict) -> None:
        event = AuditEvent(
            event_id=f"{event_type}-{task_id}-{datetime.now(timezone.utc).timestamp():.0f}",
            task_id=task_id,
            event_type=event_type,
            actor="orchestrator",
            detail=detail,
            occurred_at=datetime.now(timezone.utc),
        )
        try:
            self._store.append_audit_event(event)
        except Exception:
            pass
