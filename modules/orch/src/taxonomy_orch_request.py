"""Orch-domain request/response VOs (AES taxonomy layer).

Pure-data VOs for the file-based orchestration lane. The CLI surface
builds an ``OrchRequest`` from argv; the agent orchestrator routes it to
the right capability; the capability returns an ``OrchResult`` whose
``payload`` is the JSON document the verb emits.

The payload is an opaque dict so the surface stays a thin translator —
the same pattern the worktree feature uses.

Run directory layout (``run_dir`` is an absolute path, never a shared
state object; one Run per skill invocation)::

    <run_dir>/
      run.json                    # run manifest (id, objective, created_at)
      <worker>.pid                # worker PID file
      <worker>.log                # worker stdout/stderr transcript
      <worker>.spec               # the spec text the worker was launched with
      <worker>.done.json          # {"outcome": "succeeded"|"failed", "summary": ...}
      <worker>.blocked.json       # {"message": "..."}
      <worker>.cwd                # optional CWD binding record
      inbox/<agent>.jsonl         # two-way mailbox: one JSONL file per agent
      gate-<n>.subject            # gate subject
      gate-<n>.context            # gate context
      gate-<n>.resolution         # gate resolution (approved/denied + note)
      tasks.json                  # task DAG: {"tasks": [{id, subject, depends_on, ...}]}

Two-way messaging model: a worker that finishes (or asks a question) calls
``orch send --to <coordinator> --type <worker_done|report|question> --body ...``
which appends a JSON record to the coordinator's inbox file; the
coordinator reads it with ``orch inbox --as <coordinator>`` and answers with
``orch reply --to <worker>`` (or spawns a fresh worker — there is no
persistent dispatch handle in this lane, so follow-ups are fresh workers).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

#: The orchestration verbs dispatched by the surface.
ORCH_ACTIONS: tuple[str, ...] = (
    "run-create",
    "run-use",
    "worker-start",
    "worker-show",
    "worker-read",
    "worker-stop",
    "worker-wait",
    "worker-teardown",
    "send",
    "reply",
    "inbox",
    "gate-create",
    "gate-resolve",
    "gate-list",
    "task-create",
    "task-list",
    "task-dispatch-ready",
    "task-settle",
)


@dataclass(frozen=True)
class OrchRequest:
    """Request dispatched to the orchestration capability.

    ``action`` is one of ``ORCH_ACTIONS``. All fields mirror the CLI
    flags; unused fields stay at their defaults for a given action.

    The orchestrator and every capability treat ``run_dir`` as the single
    source of truth for Run state; when empty, capabilities resolve it
    from the repo (``~/develop/<repo>/orch/current``) so a skill can
    drive one Run across many ``sdc orch`` invocations without passing
    the path around.
    """

    action: str = "run-create"
    run_dir: str = ""
    # run-create / run-use
    objective: str = ""
    repo: str = ""
    # worker-start
    worker: str = ""
    spec: str = ""
    cwd: str = ""
    cli: str = ""
    extra_args: str = ""
    no_session: bool = False
    model: str = ""
    # worker-show / worker-read / worker-stop
    tail_lines: int = 50
    # worker-wait
    timeout_s: int = 0
    poll_s: int = 10
    # send / reply / inbox
    to: str = ""
    from_agent: str = ""
    mtype: str = ""
    body: str = ""
    message_id: str = ""
    payload: str = ""
    # gate-create / gate-resolve
    gate: str = ""
    subject: str = ""
    context: str = ""
    resolution: str = ""
    note: str = ""
    # task-create / task-settle
    tasks: str = ""
    task_id: str = ""
    outcome: str = ""
    summary: str = ""


@dataclass(frozen=True)
class OrchResult:
    """Result returned by the orchestration capability.

    ``payload`` is the JSON-serialisable document the verb produced
    (the run manifest, a worker status, an inbox listing, a gate
    resolution, the ready task set, ...). ``exit_code`` is the process
    exit code the surface returns (0 success, 1 classified runtime
    failure, 2 usage error).
    """

    payload: dict[str, Any] = field(default_factory=dict)
    exit_code: int = 0
    message: str = ""
