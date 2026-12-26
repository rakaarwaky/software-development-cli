"""Orch task-DAG capability (AES capabilities layer).

Implements ``IOrchTaskProtocol``: a JSON task DAG in the Run dir. Tasks
carry an ``id``, a ``subject``, and a ``depends_on`` list. A task is
*ready* when every dependency is settled with ``outcome=succeeded``;
a *settle* records a task's outcome from a worker's ``.done.json``.

Validation (DR-S2-010 / DR-S2-017 / DR-S1-001): task entries must be
objects with unique ids, and every ``depends_on`` reference must name a
task present in the DAG — dangling references are rejected at
``task-create`` so they can never release a task early.
"""

from __future__ import annotations

import json

from orch.src.contract_orch_protocol import IOrchTaskProtocol
from orch.src.taxonomy_orch_request import OrchRequest, OrchResult
from orch.src.utility_orch_helper import (
    TASK_FAILED,
    TASK_SUCCEEDED,
    orch_usage_error,
    read_signal,
    read_tasks,
    ready_tasks,
    run_lock,
    task_status,
    tasks_path,
    utc_stamp,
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
        from orch.src.utility_orch_helper import materialize_run_dir

        run_dir = materialize_run_dir(request.run_dir, request.repo)
        doc = _parse_tasks_doc(request.tasks)
        # Normalise: ensure every task has an id, subject, and depends_on.
        for i, task in enumerate(doc["tasks"]):
            if not task.get("id"):
                task["id"] = f"t{i + 1}"
            task.setdefault("subject", "")
            task.setdefault("depends_on", [])
            task.setdefault("status", "")
        path = tasks_path(run_dir)
        with run_lock(run_dir):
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
                "ready_count": len(ready),
                "dispatches": [
                    {"id": tid, "subject": (by_id.get(tid) or {}).get("subject", "")}
                    for tid in ready
                ],
            },
            exit_code=0,
        )

    def settle(self, request: OrchRequest) -> OrchResult:
        from orch.src.utility_orch_helper import materialize_run_dir

        run_dir = materialize_run_dir(request.run_dir, request.repo)
        if not request.task_id:
            raise _usage("orch: task-settle requires --task <id>")
        if request.outcome not in ("", TASK_SUCCEEDED, TASK_FAILED):
            raise _usage("orch: task-settle --outcome must be 'succeeded' or 'failed'")
        outcome = request.outcome or _outcome_from_signal(run_dir, request.task_id)
        if not outcome:
            raise _usage("orch: task-settle requires --outcome (no signal file yet)")
        # DR-S2-003 + DR-S2-008: an exclusive lock serialises the
        # read-modify-write across concurrent settle invocations, and an
        # unknown task id raises the usage error instead of a silent no-op.
        with run_lock(run_dir):
            doc = read_tasks(run_dir)
            matched = False
            for task in doc["tasks"]:
                if task.get("id") == request.task_id:
                    task["status"] = outcome
                    task["settled_at"] = utc_stamp()
                    if request.summary:
                        task["summary"] = request.summary
                    matched = True
                    break
            if not matched:
                raise _usage(f"orch: task-settle: unknown task {request.task_id!r}")
            write_tasks(run_dir, doc)
        return OrchResult(
            payload={"task": request.task_id, "outcome": outcome},
            exit_code=0,
        )

    # ─── Block 3: Module Helpers ───────────────────────────────────────

    def __repr__(self) -> str:
        return "CapabilitiesOrchTask()"


def _parse_tasks_doc(raw: str) -> dict:
    """Parse + validate the task DAG document (all errors are usage)."""
    if not raw or not raw.strip():
        raise _usage("orch: task-create requires --tasks '<json>'")
    try:
        doc = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise _usage(f"orch: --tasks must be JSON: {exc}")
    if not isinstance(doc, dict) or not isinstance(doc.get("tasks"), list):
        raise _usage('orch: --tasks must be {"tasks": [{...}]}')
    tasks = doc["tasks"]
    # DR-S2-010: every entry must be an object (no lists/strings/nulls).
    for index, task in enumerate(tasks):
        if not isinstance(task, dict):
            raise _usage(f"orch: --tasks entry {index} must be a JSON object")
    # DR-S2-017: ids must be unique, including generated t<N> collisions.
    seen: set[str] = set()
    for i, task in enumerate(tasks):
        tid = str(task.get("id") or f"t{i + 1}")
        if tid in seen:
            raise _usage(f"orch: --tasks has duplicate task id {tid!r}")
        seen.add(tid)
    # DR-S1-001: every depends_on reference must name a known task.
    for task in tasks:
        deps = task.get("depends_on")
        if deps is None:
            continue
        if not isinstance(deps, list):
            raise _usage(f"orch: task {task.get('id')!r} depends_on must be a list")
        for dep in deps:
            if dep not in seen:
                raise _usage(
                    f"orch: task {str(task.get('id'))!r} depends on unknown task {dep!r}"
                )
    return doc


def _outcome_from_signal(run_dir: str, task_id: str) -> str:
    """Infer a task outcome from its worker signal files, if any exist."""
    signal = read_signal(run_dir, task_id)
    if signal["state"] == "settled":
        return TASK_SUCCEEDED if signal["outcome"] == "succeeded" else TASK_FAILED
    if signal["state"] == "blocked":
        return TASK_FAILED
    return ""


def _usage(message: str) -> Exception:
    """Build the classified usage error for this capability."""
    return orch_usage_error(message)
