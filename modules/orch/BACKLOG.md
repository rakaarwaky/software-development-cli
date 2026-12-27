# BACKLOG — Orchestration Lane

## Progress Overview

The orchestration lane feature implements the file-based, stdlib-only
replacement for Orca's supervised-worker orchestration surface: launch a
headless CLI worker as one background OS process, block on its
settlement, exchange two-way messages via per-agent inbox JSONL files,
record decision gates, and settle a task DAG — all through Run-dir
files, no Orca runtime dependency.

## Backlog Status

### FR-ORCH-001: Worker lifecycle (launch / inspect / settle)

| Aspect       | Detail                                       |
|--------------|----------------------------------------------|
| State        | Done                                         |
| Done         | `capabilities_orch_worker.py` implements start/show/read/stop/teardown; PID-file tracking, CWD binding, SIGTERM fence; `capabilities_orch_wait.py` implements bounded poll-wait; agent routes all six worker verbs |
| In Progress  | None                                         |
| Risk         | None — no persistent dispatch handle by design (follow-up tasks are fresh workers) |
| Updated      | 2026-12-27                                   |

### FR-ORCH-002: Two-way mailbox (send / inbox / reply)

| Aspect       | Detail                                       |
|--------------|----------------------------------------------|
| State        | Done                                         |
| Done         | `capabilities_orch_mailbox.py` implements send/inbox/reply over per-agent inbox JSONL files; `worker_done` messages require a non-empty body; structured `--payload` (JSON object) is validated on send |
| In Progress  | None                                         |
| Risk         | None                                         |
| Updated      | 2026-12-27                                   |

### FR-ORCH-003: Decision gates

| Aspect       | Detail                                       |
|--------------|----------------------------------------------|
| State        | Done                                         |
| Done         | `capabilities_orch_gate.py` implements create/resolve/list over `gate-<n>.{subject,context,resolution}` files; open gate = no resolution file; resolution restricted to approved/denied |
| In Progress  | None                                         |
| Risk         | None                                         |
| Updated      | 2026-12-27                                   |

### FR-ORCH-004: Task DAG

| Aspect       | Detail                                       |
|--------------|----------------------------------------------|
| State        | Done                                         |
| Done         | `capabilities_orch_task.py` implements create/list/dispatch-ready/settle over `tasks.json`; a task is ready when all its dependencies are settled-and-succeeded; outcome is inferred from the worker's signal file when not passed explicitly |
| In Progress  | None                                         |
| Risk         | None                                         |
| Updated      | 2026-12-27                                   |

### FR-ORCH-005: Run-dir lifecycle

| Aspect       | Detail                                       |
|--------------|----------------------------------------------|
| State        | Done                                         |
| Done         | `capabilities_orch_run.py` implements run-create / run-use; a fresh Run writes `run.json`; the `created` flag reports whether the manifest pre-existed |
| In Progress  | None                                         |
| Risk         | None                                         |
| Updated      | 2026-12-27                                   |

## Reference

- [ARCHITECTURE.md](../../ARCHITECTURE.md)
- [FRD.md](FRD.md)
- [PRD.md](../../PRD.md)
- [ROADMAP.md](../../ROADMAP.md)
