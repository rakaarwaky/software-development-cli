"""Orch task-DAG capability (AES capabilities layer).

Implements ``IOrchTaskProtocol``: a JSON task DAG in the Run dir.
Tasks carry an ``id``, a ``subject``, and a ``depends_on`` list. A task
is *ready* when every dependency is settled with ``outcome=succeeded``;
a *settle* records a task's outcome from a worker's ``.done.json``.
"""

from __future__ import annotations

import json

from orch.src.contract_orch_protocol import IOrchTaskProtocol
from orch.src.taxonomy_orch_request import OrchRequest, OrchResult
from orch.src.utility_orch_helper import (
    TASK_FAILED,
    TASK_SUCCEEDED,
    read_tasks,
    ready_tasks,
    task_status,
    tasks_path,
    write_json_file,
    write_tasks,
)

# ─── Block 1: Module Declaration ──────────────────────────────────────


class CapabilitiesOrchTask(IOrchTaskProtocol):
    """Task DAG capability over the Run directory."""

    def __init__(self) -> None:
        pass

    # ─── Block 2: Module Contract ──────────────────────────────────────

    def create(self, request: OrchRequest) -> OrchResult:
        from orch.src.utility_orch_helper import resolve_run_dir

        run_dir = resolve_run_dir(request.run_dir, request.repo)
        doc = _parse_tasks_doc(request.tasks)
        # Normalise: ensure every task has an id, subject, and depends_on.
        for i, task in enumerate(doc["tasks"]):
            if not task.get("id"):
                task["id"] = f"t{i + 1}"
            task.setdefault("subject", "")
            task.setdefault("depends_on", [])
            task.setdefault("status", "")
        path = tasks_path(run_dir)
        write_json_file(path, doc)
        return OrchResult(
            payload={
                "path": str(path),
                "tasks": doc["tasks"],
                "count": len(doc["tasks"]),
            },
            exit_code=0,
        )

    def list(self, request: OrchRequest) -> OrchResult:
        from orch.src.utility_orch_helper import resolve_run_dir

        run_dir = resolve_run_dir(request.run_dir, request.repo)
        doc = read_tasks(run_dir)
        rows = []
        for task in doc["tasks"]:
            tid = task.get("id", "")
            rows.append(
                {
                    **task,
                    "status": task_status(run_dir, tid),
                }
            )
        return OrchResult(payload={"tasks": rows}, exit_code=0)

    def dispatch_ready(self, request: OrchRequest) -> OrchResult:
        from orch.src.utility_orch_helper import resolve_run_dir

        run_dir = resolve_run_dir(request.run_dir, request.repo)
        ready = ready_tasks(run_dir)
        doc = read_tasks(run_dir)
        by_id = {t.get("id"): t for t in doc["tasks"]}
        return OrchResult(
            payload={
                "ready": ready,
                "dispatches": [
                    {"id": tid, "subject": (by_id.get(tid) or {}).get("subject", "")}
                    for tid in ready
                ],
            },
            exit_code=0,
        )

    def settle(self, request: OrchRequest) -> OrchResult:
        from orch.src.utility_orch_helper import resolve_run_dir

        run_dir = resolve_run_dir(request.run_dir, request.repo)
        if not request.task_id:
            raise _usage("orch: task-settle requires --task <id>")
        if request.outcome not in ("", TASK_SUCCEEDED, TASK_FAILED):
            raise _usage("orch: task-settle --outcome must be 'succeeded' or 'failed'")
        outcome = request.outcome or _outcome_from_signal(run_dir, request.task_id)
        if not outcome:
            raise _usage("orch: task-settle requires --outcome (no signal file yet)")
        doc = read_tasks(run_dir)
        for task in doc["tasks"]:
            if task.get("id") == request.task_id:
                task["status"] = outcome
                task["settled_at"] = _utc_stamp()
                if request.summary:
                    task["summary"] = request.summary
                break
        write_tasks(run_dir, doc)
        return OrchResult(
            payload={"task": request.task_id, "outcome": outcome},
            exit_code=0,
        )

    # ─── Block 3: Module Helpers ───────────────────────────────────────

    def __repr__(self) -> str:
        return "CapabilitiesOrchTask()"


def _parse_tasks_doc(raw: str) -> dict:
    if not raw or not raw.strip():
        raise _usage("orch: task-create requires --tasks '<json>'")
    try:
        doc = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise _usage(f"orch: --tasks must be JSON: {exc}")
    if not isinstance(doc, dict) or not isinstance(doc.get("tasks"), list):
        raise _usage('orch: --tasks must be {"tasks": [{...}]}')
    return doc


def _outcome_from_signal(run_dir: str, task_id: str) -> str:
    """Infer a task outcome from its worker signal files, if any exist."""
    from orch.src.utility_orch_helper import read_signal

    signal = read_signal(run_dir, task_id)
    if signal["state"] == "settled":
        return TASK_SUCCEEDED if signal["outcome"] == "succeeded" else TASK_FAILED
    if signal["state"] == "blocked":
        return TASK_FAILED
    return ""


def _utc_stamp() -> str:
    from datetime import datetime, timezone

    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _usage(message: str) -> Exception:
    from shared.src.taxonomy_sdc_error import OrchUsageError

    return OrchUsageError(message)
