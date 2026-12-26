# FRD — Orchestration Lane

## Feature Overview

```text
[Surface] --> [AgentOrch] --> [CapabilitiesOrchRun / -Worker / -Wait / -Mailbox / -Gate / -Task]
[Surface] --> [utility_orch_helper] (shared stateless Run-dir logic)
[AgentOrch] --> [IOrchAggregate] (contract)
[Capabilities...] --> [IOrchWorkerProtocol / IOrchWaitProtocol / IOrchMailboxProtocol / IOrchGateProtocol / IOrchTaskProtocol / IOrchRunProtocol] (contracts)
```

The **Orchestration Lane** feature is the stdlib-only, file-based
replacement for Orca's supervised-worker orchestration surface. It lets a
coordinator agent spawn headless CLI workers, block on their settlement,
exchange two-way messages, record decision gates, and settle a task DAG —
all through Run-dir files, no Orca runtime or Electron/TS dependency.

The lane is **file-based by design**: a worker is one OS process
(`cd <cwd> && $CLI … -p "<spec>"`) launched in the background and tracked
by a PID file. A worker reports its outcome by writing a
`<worker>.done.json` / `<worker>.blocked.json` signal file, and reports
back to the coordinator by appending a message to the coordinator's inbox
JSONL file. There is **no persistent dispatch handle** in this lane — a
follow-up task is a fresh worker, not a live-session handoff.

One Run is an absolute directory (the single source of truth for that
orchestration's state, never a shared state object) holding the manifest,
per-worker PID / log / spec / signal files, a `gate-<n>.*` set, the task
DAG, and an `inbox/<agent>.jsonl` per-agent mailbox. When a Run dir is
not passed explicitly, it resolves to `~/develop/<repo>/orch/current` so a
skill can drive one Run across many `sdc orch` invocations.

The surface exposes eighteen verbs under `sdc orch <verb>`:
`run-create`, `run-use`, `worker-start`, `worker-show`, `worker-read`,
`worker-stop`, `worker-wait`, `worker-teardown`, `send`, `reply`,
`inbox`, `gate-create`, `gate-resolve`, `gate-list`, `task-create`,
`task-list`, `task-dispatch-ready`, `task-settle`.

## Functional Requirements

### FR-ORCH-001: Worker lifecycle (launch / inspect / settle)

**Description:**
The feature shall launch a headless CLI worker as one background OS
process, record its PID and log, inspect it on demand, read its log tail,
fence/stop a stuck one, and settle every live worker in a Run.

#### Business Logic
- `worker-start` launches `cd <cwd> && $CLI [-p] [--no-session] -- <spec>`
  via `subprocess.Popen` with `start_new_session=True` so the worker
  survives the coordinator's exit. The Run-dir signal contract is
  inlined into the spec so the worker knows where to write its outcome.
- A fresh PID file is written per worker; `worker-show` reports alive
  state (via `kill -0`), the settled/blocked signal, and the CWD record.
- `worker-wait` blocks on a bounded deadline (poll interval), returning
  the worker's settlement state or `timed_out=true` when the deadline
  elapses.
- `worker-stop` sends SIGTERM to a live worker and drops its PID file.
- `worker-teardown` SIGTERMs every live worker in the Run and drops all
  PID files (idempotent).

#### Edge Cases
- A missing `--worker` or `--cli` raises the classified usage error.
- An unlaunchable CLI (OSError) raises `OrchError` carrying the OS detail.
- A worker that already exited before its signal file is read is settled
  from whatever signal files exist.

#### Technical Specification
| Aspect | Detail |
|--------|--------|
| **Input** | `--worker`, `--cli`, `--spec` (required); `--cwd`, `--no-session`, `--model`, `--extra-args` (optional); source: CLI flags |
| **Output** | JSON object `{pid, run_dir, log, spec, signal_done, signal_blocked}` written to stdout; `exit_code` 0 on success, 1 on launch failure |
| **Protocol** | `IOrchWorkerProtocol`, `IOrchWaitProtocol` |
| **Method** | `start`, `show`, `read`, `stop`, `teardown`, `wait` |
| **Event** | `worker_launched`, `worker_settled`, `worker_blocked` |
| **Error** | `OrchUsageError` for missing required flags; `OrchError` when the CLI cannot be launched |

#### Test
| Context | When Action | Then Observable Result |
|---------|-------------|------------------------|
| Launchable CLI | worker-start with valid cli + spec | PID file written; log opened; payload carries pid/run_dir/log |
| Running worker | worker-wait with a deadline | blocks until settled or timed_out=true |
| Stuck worker | worker-stop | SIGTERM sent; PID file dropped |

#### Metric
| Target Metric | Value |
|---------------|-------|
| Launch latency (p95) | < 200ms |
| PID-file write success rate | 100% |

#### Error Message Format Tests
- Missing `--worker`: asserts `OrchUsageError` message contains `orch: worker-start requires --worker`.
- Unlaunchable CLI: asserts `OrchError` message contains `orch: could not launch` and the worker name.

### FR-ORCH-002: Two-way mailbox (send / inbox / reply)

**Description:**
The feature shall provide a file-based two-way messaging lane: a worker
(or coordinator) that finishes a task appends a message to the
recipient's inbox JSONL file; the recipient lists its inbox and answers
with a reply back to the original sender's inbox. This is the "subagent
reports to the task-giver" primitive.

#### Business Logic
- `send --to <agent> [--type worker_done|report|question|handoff] --body <text>
  [--payload <json>]` appends one JSON record to `<run_dir>/inbox/<to>.jsonl`.
- `worker_done` messages must carry a non-empty body.
- `inbox --as <agent>` lists one agent's mailbox with read/unread counts.
- `reply --to <sender>` appends a reply to the original sender's inbox.

#### Edge Cases
- A malformed `--payload` raises the classified usage error.
- An invalid agent name (filesystem-unsafe) raises `OrchError`.

#### Technical Specification
| Aspect | Detail |
|--------|--------|
| **Input** | `--to` (required), `--type`, `--body`, `--payload`; source: CLI flags |
| **Output** | JSON object `{sent, inbox}` (send/reply) or `{agent, count, unread, messages}` (inbox); `exit_code` 0 |
| **Protocol** | `IOrchMailboxProtocol` |
| **Method** | `send`, `inbox`, `reply` |
| **Event** | `message_sent`, `message_read` |
| **Error** | `OrchUsageError` for empty `worker_done` body or malformed payload; `OrchError` for unsafe agent name |

#### Test
| Context | When Action | Then Observable Result |
|---------|-------------|------------------------|
| Fresh lane | send worker_done to coordinator | one record appended to coordinator's inbox JSONL |
| coordinator | inbox --as coordinator | count=1; the worker_done body is present |
| coordinator | reply --to worker | a reply record appended to worker's inbox |

#### Metric
| Target Metric | Value |
|---------------|-------|
| Inbox read latency (p95) | < 50ms |
| Message round-trip fidelity | 100% |

#### Error Message Format Tests
- Empty `worker_done` body: asserts `OrchUsageError` message contains `orch: worker_done requires --body`.
- Malformed payload: asserts `OrchUsageError` message contains `orch: --payload must be a JSON object`.

### FR-ORCH-003: Decision gates

**Description:**
The feature shall create, resolve, and list file-based decision gates that
block a task at a round-cap escalation.

#### Business Logic
- `gate-create --gate <n> --subject <text> [--context <text>]` writes the
  subject (and optional context) files; the gate is open.
- `gate-resolve --gate <n> --resolution approved|denied [--note <text>]`
  writes the resolution file; the gate is resolved.
- `gate-list` returns every gate with its state (`open` / `resolved`).

#### Edge Cases
- Resolving a gate that does not exist raises the classified usage error.
- A resolution other than `approved`/`denied` raises the usage error.

#### Technical Specification
| Aspect | Detail |
|--------|--------|
| **Input** | `--gate`, `--subject` (create); `--gate`, `--resolution`, `--note` (resolve); source: CLI flags |
| **Output** | JSON object `{gate, subject, context, state, path}` (create), `{gate, resolution, state}` (resolve), `{gates, open, open_count}` (list); `exit_code` 0 |
| **Protocol** | `IOrchGateProtocol` |
| **Method** | `create`, `resolve`, `list` |
| **Event** | `gate_opened`, `gate_resolved` |
| **Error** | `OrchUsageError` for missing gate/subject or invalid resolution |

#### Test
| Context | When Action | Then Observable Result |
|---------|-------------|------------------------|
| Open gate | gate-list | state=open |
| Resolved gate | gate-list | state=resolved |

#### Metric
| Target Metric | Value |
|---------------|-------|
| Gate list latency (p95) | < 20ms |

#### Error Message Format Tests
- Missing `--gate`: asserts `OrchUsageError` message contains `orch: gate-create requires --gate`.
- Invalid resolution: asserts `OrchUsageError` message contains `orch: --resolution must be 'approved' or 'denied'`.

### FR-ORCH-004: Task DAG

**Description:**
The feature shall maintain a JSON task DAG and settle it as workers
complete.

#### Business Logic
- `task-create --tasks '<json>'` writes `tasks.json`; tasks are
  normalised to carry `id`, `subject`, `depends_on`, and `status`.
- `task-list` returns the DAG with each task's live status
  (pending / running / succeeded / failed).
- `task-dispatch-ready` lists tasks whose dependencies are all
  settled-and-succeeded.
- `task-settle --task <id> [--outcome succeeded|failed] [--summary <text>]`
  records one task's outcome (inferred from the worker's signal when
  omitted).

#### Edge Cases
- A `--tasks` payload that is not a JSON object with a `tasks` list raises
  the classified usage error.
- Settling a task id not present in the DAG raises the usage error.

#### Technical Specification
| Aspect | Detail |
|--------|--------|
| **Input** | `--tasks` (create); `--task`, `--outcome`, `--summary` (settle); source: CLI flags |
| **Output** | JSON object `{tasks, count}` (create/list), `{ready, ready_count}` (dispatch-ready), `{task, outcome, state}` (settle); `exit_code` 0 |
| **Protocol** | `IOrchTaskProtocol` |
| **Method** | `create`, `list`, `dispatch_ready`, `settle` |
| **Event** | `task_created`, `task_settled` |
| **Error** | `OrchUsageError` for malformed DAG or unknown task id |

#### Test
| Context | When Action | Then Observable Result |
|---------|-------------|------------------------|
| t2 depends on t1 | t1 succeeded, task-dispatch-ready | t2 is ready |
| Worker writes t1.done.json | task-settle t1 (no --outcome) | outcome inferred = succeeded |

#### Metric
| Target Metric | Value |
|---------------|-------|
| DAG settle latency (p95) | < 20ms |

#### Error Message Format Tests
- Malformed DAG: asserts `OrchUsageError` message contains `orch: --tasks must be a JSON object with a "tasks" list`.
- Unknown task: asserts `OrchUsageError` message contains `orch: task` and the id.

### FR-ORCH-005: Run-dir lifecycle

**Description:**
The feature shall create a fresh Run dir with its manifest and resume
coordinating the repo's current Run.

#### Business Logic
- `run-create` writes `run.json` (id, objective, status, created_at) into
  a fresh per-run dir; the `created` flag reports whether the manifest
  pre-existed.
- `run-use` resolves the repo's current Run dir (creating it idempotently)
  and returns its path and manifest state.

#### Edge Cases
- An explicit `--run-dir` wins over the repo-resolved path.
- A missing `--repo` is resolved from the git toplevel.

#### Technical Specification
| Aspect | Detail |
|--------|--------|
| **Input** | `--repo`, `--objective` (create); `--repo` (use); source: CLI flags |
| **Output** | JSON object `{run_dir, id, objective, status, created}`; `exit_code` 0 |
| **Protocol** | `IOrchRunProtocol` |
| **Method** | `create`, `use` |
| **Event** | `run_created` |
| **Error** | `OrchError` when the Run dir cannot be created |

#### Test
| Context | When Action | Then Observable Result |
|---------|-------------|------------------------|
| Fresh repo | run-create | new Run dir created; `created=true` |
| Existing Run | run-create with a pre-existing manifest | manifest untouched; `created=false` |

#### Metric
| Target Metric | Value |
|---------------|-------|
| Run-create latency (p95) | < 30ms |

#### Error Message Format Tests
- Uncreatable Run dir: asserts `OrchError` message contains `orch: could not create run dir`.

## Public Interface

| Aspect     | Detail                |
|------------|-----------------------|
| Agent      | `AgentOrch`          |
| Aggregate  | `IOrchAggregate`     |
| Method     | `execute(request)`   |
| Request    | `OrchRequest`        |
| Response   | `OrchResult`         |

## Reference

| Artifact     | Purpose                                        | Link |
|--------------|------------------------------------------------|------|
| PRD          | Business goals, user stories, and scope        | [PRD.md](../../PRD.md) |
| Backlog      | Task tracking, epics, and implementation status | [BACKLOG.md](BACKLOG.md) |
| Roadmap      | Timeline, phasing, and dependencies            | [ROADMAP.md](../../ROADMAP.md) |
| Architecture | Layer contract and linter rule catalog         | [ARCHITECTURE.md](../../ARCHITECTURE.md) |
