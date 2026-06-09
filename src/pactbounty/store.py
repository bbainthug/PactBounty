"""Local file persistence for PactBounty tasks and artefacts.

Directory layout under data_dir:
    tasks/{task_id}/task.json
    tasks/{task_id}/submissions/{submission_id}.json
    tasks/{task_id}/acceptance_results/{result_id}.json
    tasks/{task_id}/policy_checks/{check_id}.json
    tasks/{task_id}/pact_summary.json
    tasks/{task_id}/settlement_receipt.json
    tasks/{task_id}/audit_events.jsonl

Rules:
- create_task raises DataExistsError if task already exists.
- save_task is the explicit overwrite path.
- append_audit_event always appends (JSONL, never overwrites).
- update_status validates the transition before writing.
"""

import json
from datetime import datetime, timezone
from pathlib import Path

from .models import (
    ALLOWED_TRANSITIONS,
    AcceptanceResult,
    AuditEvent,
    BountyStatus,
    BountyTask,
    PactSummary,
    PolicyCheckSummary,
    SettlementReceipt,
    Submission,
)


class PactBountyError(Exception):
    """Base exception for PactBounty storage errors."""


class TaskNotFoundError(PactBountyError):
    """Raised when a task or artefact is not found."""


class DataExistsError(PactBountyError):
    """Raised when attempting to overwrite existing data without explicit update."""


class InvalidStatusTransitionError(PactBountyError):
    """Raised when a status transition is not allowed by ALLOWED_TRANSITIONS."""


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _write_json(path: Path, data: dict, overwrite: bool = False) -> None:
    if path.exists() and not overwrite:
        raise DataExistsError(
            f"Data already exists at {path} — use an explicit update operation"
        )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, default=str), encoding="utf-8")


def _read_json(path: Path) -> dict:
    if not path.exists():
        raise TaskNotFoundError(f"Not found: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


# ---------------------------------------------------------------------------
# TaskStore
# ---------------------------------------------------------------------------

class TaskStore:
    """File-based persistence for all PactBounty task artefacts."""

    def __init__(self, data_dir: Path) -> None:
        self.data_dir = Path(data_dir)

    def _task_dir(self, task_id: str) -> Path:
        return self.data_dir / "tasks" / task_id

    # ── Task ------------------------------------------------------------------

    def create_task(self, task: BountyTask) -> None:
        """Write a new task. Raises DataExistsError if task_id already exists."""
        path = self._task_dir(task.task_id) / "task.json"
        _write_json(path, task.model_dump(mode="json"), overwrite=False)

    def save_task(self, task: BountyTask) -> None:
        """Overwrite task (explicit update — no guard)."""
        path = self._task_dir(task.task_id) / "task.json"
        _write_json(path, task.model_dump(mode="json"), overwrite=True)

    def load_task(self, task_id: str) -> BountyTask:
        """Load task by ID. Raises TaskNotFoundError if not found."""
        path = self._task_dir(task_id) / "task.json"
        return BountyTask.model_validate(_read_json(path))

    def update_status(self, task_id: str, new_status: BountyStatus) -> BountyTask:
        """Update task status with transition validation. Persists change."""
        task = self.load_task(task_id)
        allowed = ALLOWED_TRANSITIONS.get(task.status, set())
        if new_status not in allowed:
            raise InvalidStatusTransitionError(
                f"Cannot transition '{task.status.value}' → '{new_status.value}'. "
                f"Allowed: {sorted(s.value for s in allowed)}"
            )
        updated = task.model_copy(
            update={"status": new_status, "updated_at": datetime.now(timezone.utc)}
        )
        self.save_task(updated)
        return updated

    def list_task_ids(self) -> list[str]:
        """Return all task IDs in the store."""
        tasks_root = self.data_dir / "tasks"
        if not tasks_root.exists():
            return []
        return [d.name for d in sorted(tasks_root.iterdir()) if d.is_dir()]

    # ── Submission ------------------------------------------------------------

    def save_submission(self, submission: Submission) -> None:
        """Save submission. Raises DataExistsError if submission_id already exists."""
        path = (
            self._task_dir(submission.task_id)
            / "submissions"
            / f"{submission.submission_id}.json"
        )
        _write_json(path, submission.model_dump(mode="json"), overwrite=False)

    def load_submission(self, task_id: str, submission_id: str) -> Submission:
        path = self._task_dir(task_id) / "submissions" / f"{submission_id}.json"
        return Submission.model_validate(_read_json(path))

    def list_submissions(self, task_id: str) -> list[Submission]:
        """Return all submissions for a task, sorted by version ascending."""
        sub_dir = self._task_dir(task_id) / "submissions"
        if not sub_dir.exists():
            return []
        return sorted(
            [
                Submission.model_validate(json.loads(p.read_text(encoding="utf-8")))
                for p in sub_dir.glob("*.json")
            ],
            key=lambda s: s.version,
        )

    # ── Acceptance Result -----------------------------------------------------

    def save_acceptance_result(self, result: AcceptanceResult) -> None:
        """Save acceptance result. Raises DataExistsError if result_id already exists."""
        path = (
            self._task_dir(result.task_id)
            / "acceptance_results"
            / f"{result.result_id}.json"
        )
        _write_json(path, result.model_dump(mode="json"), overwrite=False)

    def load_acceptance_result(self, task_id: str, result_id: str) -> AcceptanceResult:
        path = self._task_dir(task_id) / "acceptance_results" / f"{result_id}.json"
        return AcceptanceResult.model_validate(_read_json(path))

    # ── Pact Summary ----------------------------------------------------------

    def save_pact_summary(self, summary: PactSummary) -> None:
        """Save pact summary. Raises DataExistsError if already exists."""
        path = self._task_dir(summary.task_id) / "pact_summary.json"
        _write_json(path, summary.model_dump(mode="json"), overwrite=False)

    def load_pact_summary(self, task_id: str) -> PactSummary:
        path = self._task_dir(task_id) / "pact_summary.json"
        return PactSummary.model_validate(_read_json(path))

    # ── Policy Check ----------------------------------------------------------

    def save_policy_check(self, check: PolicyCheckSummary) -> None:
        path = (
            self._task_dir(check.task_id)
            / "policy_checks"
            / f"{check.check_id}.json"
        )
        _write_json(path, check.model_dump(mode="json"), overwrite=False)

    def load_policy_check(self, task_id: str, check_id: str) -> PolicyCheckSummary:
        path = self._task_dir(task_id) / "policy_checks" / f"{check_id}.json"
        return PolicyCheckSummary.model_validate(_read_json(path))

    # ── Settlement Receipt ----------------------------------------------------

    def save_settlement_receipt(self, receipt: SettlementReceipt) -> None:
        """Save settlement receipt. Raises DataExistsError if already exists."""
        path = self._task_dir(receipt.task_id) / "settlement_receipt.json"
        _write_json(path, receipt.model_dump(mode="json"), overwrite=False)

    def load_settlement_receipt(self, task_id: str) -> SettlementReceipt:
        path = self._task_dir(task_id) / "settlement_receipt.json"
        return SettlementReceipt.model_validate(_read_json(path))

    # ── Settlement Intent (pre-confirmation persistence) ─────────────────────

    def save_settlement_intent(self, task_id: str, intent_data: dict) -> None:
        """Persist settlement intent before CAW call. Always overwrites (recovery path)."""
        path = self._task_dir(task_id) / "settlement_intent.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        _write_json(path, intent_data, overwrite=True)

    def load_settlement_intent(self, task_id: str) -> dict:
        """Load persisted intent. Raises TaskNotFoundError if absent."""
        path = self._task_dir(task_id) / "settlement_intent.json"
        return _read_json(path)

    # ── Audit Events ----------------------------------------------------------

    def append_audit_event(self, event: AuditEvent) -> None:
        """Append one audit event to the task's JSONL log (never overwrites)."""
        path = self._task_dir(event.task_id) / "audit_events.jsonl"
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(event.model_dump(mode="json"), default=str) + "\n")

    def load_audit_events(self, task_id: str) -> list[AuditEvent]:
        """Return all audit events for a task in append order."""
        path = self._task_dir(task_id) / "audit_events.jsonl"
        if not path.exists():
            return []
        events = []
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line:
                events.append(AuditEvent.model_validate(json.loads(line)))
        return events
