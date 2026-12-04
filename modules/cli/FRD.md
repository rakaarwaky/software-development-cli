# FRD — CLI Surface

## Feature Overview

The CLI surface is the user-facing entry point for `sdc`. It parses argv,
dispatches to the host, memory, and planner capabilities via their
contract aggregates, and renders JSON output to stdout.

## Functional Requirements

### FR-CLI-001: Subcommand Dispatch

**Description:** Parse argv and route `sdc <host|memory|validate-plan|issue|worktree|git>` to the correct capability aggregate, rendering JSON output to stdout with a stable exit code.

#### Business Logic
- Validate the subcommand is one of `host`, `memory`, `validate-plan`, `issue`, `worktree`, or `git`.
- Validate required flags and positional arguments for each subcommand.
- Route the request to the injected capability aggregate and return its result.

#### Edge Cases
- Unknown subcommand exits with code 2 and no stdout output.
- Missing required argument exits with code 2 and no stdout output.
- Unwired capability raises a classified `*NotWiredError` with its configured exit code.
- Worktree and git classified failures emit a JSON `{"error", "class"}` object to stderr; other classified failures emit a plain `sdc: <message>` line to stderr.

#### Technical Specification
| Aspect | Detail |
|--------|--------|
| **Input** | `sdc <host|memory|validate-plan|issue|worktree|git> [flags]` |
| **Output** | JSON on stdout, exit code on stderr |
| **Protocol** | `IHostAggregate`, `IMemoryAggregate`, `IPlanAggregate`, `IIssueAggregate`, `IWorktreeAggregate`, `IGitAggregate` |
| **Method** | `cmd_sdc(argv)` → `int` |
| **Event** | none |
| **Error** | `SdcError` subclasses → formatted to stderr with exit code |

#### Test
| Context | When Action | Then Observable Result |
|---------|-------------|------------------------|
| Valid `sdc host setup` call | Dispatch to host agent | JSON `{python, scratch_dir, run_id}` printed to stdout, exit 0 |
| Unknown subcommand `sdc bogus` | Reject with argparse error | No stdout output, exit code 2 |
| Missing required arg `sdc host setup` | Reject with argparse error | No stdout output, exit code 2 |

#### Metric
| Target Metric | Value |
|---------------|-------|
| Dispatch latency | < 10ms |
| Subcommand routing accuracy | 100% |

### FR-CLI-002: Host Subcommand

**Description:** Create a per-run artifact root via `sdc host setup`, or unlink file paths via `sdc host cleanup`.

#### Business Logic
- `setup` accepts `--subdir` as one of the 13 skill-name values: `implement`, `plan`, `planner`, `execute`, `execute-plan`, `grill`, `deep-review`, `deep-clean`, `dogfood`, `debug`, `issue-worker`, `issue`, `pr-babysit`; skill-name aliases normalize to canonical subdirs (`planner`→`plan`, `execute-plan`→`execute`, `grill`→`plan`, `issue-worker`→`issue`).
- Create `~/develop/<repo-slug>/<subdir>/{run_id}/` with mode `0o700`, where `{run_id}` is an 8-hex-character run id generated once per setup call and `<repo-slug>` is resolved from the git origin remote (fallback: toplevel dir name).
- Unlink each cleanup path independently, skipping missing paths silently; exit `1` when any removal fails, else `0`.

#### Edge Cases
- Not inside a git repository raises `HostError("not inside a git repository")`.
- No Python 3 interpreter found raises `HostError("no Python 3 interpreter found")`.
- Unknown subdir value raises `HostError` with the invalid value shown.

#### Technical Specification
| Aspect | Detail |
|--------|--------|
| **Input** | `sdc host setup --subdir <implement\|plan\|planner\|execute\|execute-plan\|grill\|deep-review\|deep-clean\|dogfood\|debug\|issue-worker\|issue\|pr-babysit>` or `sdc host cleanup <paths...>` |
| **Output** | JSON `{python, scratch_dir, run_id}` for setup; exit 0/1 for cleanup |
| **Protocol** | `IHostAggregate` |
| **Method** | `HostAgent.dispatch(HostRequest) → HostResult` |
| **Event** | none |
| **Error** | `HostError` if not a git repo or unknown subdir |

#### Test
| Context | When Action | Then Observable Result |
|---------|-------------|------------------------|
| Inside git repo with origin remote | `sdc host setup --subdir implement` | Directory created at `~/develop/<repo-slug>/implement/{run_id}/`, JSON printed |
| Inside git repo without origin remote | `sdc host setup --subdir plan` | Slug derived from toplevel dir name, directory created at `~/develop/<repo-slug>/plan/{run_id}/` |
| Not inside a git repository | `sdc host setup --subdir implement` | Error to stderr, no directory created |
| Unknown subdir value | `sdc host setup --subdir foo` | Error to stderr, no directory created |

#### Metric
| Target Metric | Value |
|---------------|-------|
| Setup latency (p95) | < 100ms |
| Directory creation success rate | 100% |

### FR-CLI-003: Memory Subcommand

**Description:** Manage per-repo memory files: resolve path, read content, read top-N patterns, or update under exclusive lock.

#### Business Logic
- Resolve `~/develop/<slug>/memory/<workspace-id>.md` for path/read/top/update.
- Return empty string for missing memory file on read; exit 0.
- Return the top-N common issue patterns (count-desc, optional category filter) as JSON via `top`; never raises on a missing file.
- Merge run specs under exclusive flock (30s/0.2s) with atomic write at mode `0o600`.

#### Edge Cases
- Missing memory file returns empty content for read with `exists: false`.
- Memory top returns count-desc patterns (or empty result) and exits 0.
- `top` rejects `--n < 1` with usage exit code 2.
- Lock acquisition timeout raises `LockTimeoutError` with exit code 3.
- Malformed JSON on stdin raises `SpecError` with exit code 4.

#### Technical Specification
| Aspect | Detail |
|--------|--------|
| **Input** | `sdc memory <path|read|update|top> [flags]` |
| **Output** | JSON or plain text depending on subcommand |
| **Protocol** | `IMemoryAggregate` |
| **Method** | `MemoryStore.execute(MemoryRequest) → MemoryResult` |
| **Event** | none |
| **Error** | `SpecError`, `LockTimeoutError`, `WorkspaceIdError` |

#### Test
| Context | When Action | Then Observable Result |
|---------|-------------|------------------------|
| Memory file exists | `sdc memory read` | File contents printed to stdout, exit 0 |
| Memory file missing | `sdc memory read` | Empty output, exit 0 |
| Update with valid JSON spec | `sdc memory update` | Merged spec, stats returned, exit 0 |
| Lock timeout | `sdc memory update` | Error to stderr, exit code 3 |
| Top patterns with N | `sdc memory top --n 5` | JSON `{"patterns": [...], "total": T, "exists": bool}`, exit 0 |
| Top patterns missing file | `sdc memory top` | JSON with `patterns: []`, `total: 0`, `exists: false`, exit 0 |

#### Metric
| Target Metric | Value |
|---------------|-------|
| Memory update atomicity | 100% |
| Lock acquisition success rate | 100% |

### FR-CLI-004: Validate-Plan Subcommand

**Description:** Validate the PR Plan DAG in a plan document and emit a JSON validation report.

#### Business Logic
- Parse `## PR Plan` section entries from the plan document.
- Validate dependency references and detect cycles in the DAG.
- Compute level assignments, max parallelism, and linearized merge order.
- Return `valid=true` with report on success; `valid=false` with errors on failure.

#### Edge Cases
- Missing `## PR Plan` section raises `PlanParseError` with exit code 4.
- Invalid DAG (cycle or missing dependency) raises `PlanValidationError` with exit code 1.
- Unreadable or missing plan document raises `PlanUsageError` with exit code 2.

#### Technical Specification
| Aspect | Detail |
|--------|--------|
| **Input** | `sdc validate-plan <plan-doc-path>` |
| **Output** | JSON report with `valid`, `pr_count`, `levels`, `max_parallelism`, `linearized_order`, `level_assignments`, `errors` |
| **Protocol** | `IPlanAggregate` |
| **Method** | `PlanValidator.execute(PlanRequest) → PlanResult` |
| **Event** | none |
| **Error** | `PlanUsageError`, `PlanValidationError` |

#### Test
| Context | When Action | Then Observable Result |
|---------|-------------|------------------------|
| Valid DAG plan doc | `sdc validate-plan plan.md` | JSON report with `valid: true`, exit 0 |
| Cyclic DAG plan doc | `sdc validate-plan plan.md` | JSON report with `valid: false`, exit 1 |
| Missing PR Plan section | `sdc validate-plan plan.md` | Error to stderr, exit code 4 |

#### Metric
| Target Metric | Value |
|---------------|-------|
| DAG validation accuracy | 100% |
| Plan parse latency | < 50ms |

## Public Interface

### Protocol API

- `IHostAggregate.dispatch(HostRequest) → HostResult`
- `IMemoryAggregate.execute(MemoryRequest) → MemoryResult`
- `IPlanAggregate.execute(PlanRequest) → PlanResult`
- `IIssueAggregate.execute(IssueRequest) → IssueResult`
- `IWorktreeAggregate.execute(WorktreeRequest) → WorktreeResult`
- `IGitAggregate.dispatch(request) → result`

### Aggregate API

- `HostAgent` implements `IHostAggregate`
- `AgentMemory` implements `IMemoryAggregate`
- `AgentPlanner` implements `IPlanAggregate`
- `IssueAgent` implements `IIssueAggregate`
- `WorktreeAgent` implements `IWorktreeAggregate`
- `AgentGit` implements `IGitAggregate`

## Reference

- [PRD.md](../../../PRD.md)
- [BACKLOG.md](BACKLOG.md)
- [ROADMAP.md](../../../ROADMAP.md)
- [ARCHITECTURE.md](../../../ARCHITECTURE.md)