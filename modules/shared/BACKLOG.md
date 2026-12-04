# BACKLOG — Shared

## Progress Overview

The shared layer is implemented: taxonomy and contract (ABC) modules for host, memory, and planner, plus the sdc common utility (arg parsing, errors, paths, output).

## Backlog Status

| ID | Status | Description | Priority |
|----|--------|-------------|----------|
| BL-SH-001 | Done | Taxonomy modules (host request/result, memory, planner) | P0 |
| BL-SH-002 | Done | Contracts as ABC + abstractmethod (protocol classes) | P0 |
| BL-SH-003 | Done | sdc common utility: parsing, errors, paths, output | P0 |
| BL-SH-004 | Done | Migrate skill helpers from `python3 scripts/*.py` to `sdc` subcommands | P0 |

### DT-HOST-001: Host Contracts

| Aspect       | Detail                                       |
|--------------|----------------------------------------------|
| State        | Done                                         |
| Done         | `contract_host_aggregate.py` defines `IHostAggregate` ABC |
| In Progress  | None                                         |
| Risk         | None                                         |
| Updated      | 2026-11-18                                   |

### DT-MEM-001: Memory Contracts

| Aspect       | Detail                                       |
|--------------|----------------------------------------------|
| State        | Done                                         |
| Done         | `contract_memory_aggregate.py` defines `IMemoryAggregate` ABC |
| In Progress  | None                                         |
| Risk         | None                                         |
| Updated      | 2026-11-18                                   |

### DT-PLAN-001: Planner Contracts

| Aspect       | Detail                                       |
|--------------|----------------------------------------------|
| State        | Done                                         |
| Done         | `contract_planner_aggregate.py` defines `IPlanAggregate` ABC |
| In Progress  | None                                         |
| Risk         | None                                         |
| Updated      | 2026-11-18                                   |

### DT-GIT-001: Git Contracts

| Aspect       | Detail                                       |
|--------------|----------------------------------------------|
| State        | Done                                         |
| Done         | `contract_git_aggregate.py` defines `IGitAggregate`; `contract_git_protocol.py` defines the watchlist/checks/gate protocols |
| In Progress  | None                                         |
| Risk         | None                                         |
| Updated      | 2026-11-30                                   |

### DT-GIT-002: Git Taxonomy

| Aspect       | Detail                                       |
|--------------|----------------------------------------------|
| State        | Done                                         |
| Done         | `taxonomy_git_request.py` defines the watchlist/checks/gate request+result VOs; `taxonomy_git_constant.py` holds watchlist/check constants |
| In Progress  | None                                         |
| Risk         | None                                         |
| Updated      | 2026-11-30                                   |

### DT-GIT-003: Git Utilities

| Aspect       | Detail                                       |
|--------------|----------------------------------------------|
| State        | Done                                         |
| Done         | `utility_git_helper.py` provides `gh_run`, `strip_ansi`, `load_watchlist`, `save_watchlist`, `watchlist_path` |
| In Progress  | None                                         |
| Risk         | None                                         |
| Updated      | 2026-11-30                                   |

### DT-SDC-001: Taxonomy Constants

| Aspect       | Detail                                       |
|--------------|----------------------------------------------|
| State        | Done                                         |
| Done         | `taxonomy_sdc_constant.py` provides artifact paths, memory config, naming patterns, exit codes |
| In Progress  | None                                         |
| Risk         | None                                         |
| Updated      | 2026-11-18                                   |

### DT-SDC-002: Taxonomy Errors

| Aspect       | Detail                                       |
|--------------|----------------------------------------------|
| State        | Done                                         |
| Done         | `taxonomy_sdc_error.py` defines `SdcError`, `WorkspaceIdError`, `LockTimeoutError`, `SpecError`, `MemoryHelperError`, `HostError`, `PlanValidationError`, `PlanUsageError` |
| In Progress  | None                                         |
| Risk         | None                                         |
| Updated      | 2026-11-18                                   |

### DT-SDC-003: Taxonomy VOs

| Aspect       | Detail                                       |
|--------------|----------------------------------------------|
| State        | Done                                         |
| Done         | `taxonomy_sdc_vo.py` defines `HostSetup`, `Pattern`, `RecentRun`, `PrEntry`, `PlanReport` |
| In Progress  | None                                         |
| Risk         | None                                         |
| Updated      | 2026-11-18                                   |

### DT-SDC-004: Common Utilities

| Aspect       | Detail                                       |
|--------------|----------------------------------------------|
| State        | Done                                         |
| Done         | `utility_sdc_common.py` provides `resolve_python`, `slugify`, `repo_slug`, `canonicalize_remote`, `sanitize_one_line`, `normalize`, `git_output` |
| In Progress  | None                                         |
| Risk         | None                                         |
| Updated      | 2026-11-18                                   |

### DT-WORKTREE-001: Worktree Taxonomy

| Aspect       | Detail                                       |
|--------------|----------------------------------------------|
| State        | Done                                         |
| Done         | `taxonomy_worktree_request.py` provides `WorktreeRequest` and `WorktreeResult` VOs |
| In Progress  | None                                         |
| Risk         | None                                         |
| Updated      | 2026-11-30                                   |

### DT-WORKTREE-002: Worktree Contracts

| Aspect       | Detail                                       |
|--------------|----------------------------------------------|
| State        | Done                                         |
| Done         | `contract_worktree_aggregate.py` defines `IWorktreeAggregate` ABC |
| In Progress  | None                                         |
| Risk         | None                                         |
| Updated      | 2026-11-30                                   |

### DT-WORKTREE-003: Worktree Protocol Contracts

| Aspect       | Detail                                       |
|--------------|----------------------------------------------|
| State        | Done                                         |
| Done         | `contract_worktree_protocol.py` defines `IWorktreeGitProtocol` and `IWorktreeManifestProtocol` ABCs |
| In Progress  | None                                         |
| Risk         | None                                         |
| Updated      | 2026-11-30                                   |

### DT-WORKTREE-004: Worktree Utility

| Aspect       | Detail                                       |
|--------------|----------------------------------------------|
| State        | Done                                         |
| Done         | `utility_worktree_helper.py` provides manifest paths, JSON read/write, status transitions, git worktree wrappers |
| In Progress  | None                                         |
| Risk         | None                                         |
| Updated      | 2026-11-30                                   |

### DT-WORKTREE-005: Worktree Error Types

| Aspect       | Detail                                       |
|--------------|----------------------------------------------|
| State        | Done                                         |
| Done         | `taxonomy_sdc_error.py` adds `WorktreeError`, `WorktreeUsageError`, `WorktreeSpecError`, `WorktreeNotWiredError` |
| In Progress  | None                                         |
| Risk         | None                                         |
| Updated      | 2026-11-30                                   |

## Reference

| Artifact     | Purpose                                    | Link |
|--------------|--------------------------------------------|------|
| DATA         | Shared data requirements specification     | [DATA.md](DATA.md) |
| ARCHITECTURE | System boundaries, tech stack, and infra   | [ARCHITECTURE.md](../../ARCHITECTURE.md) |
| FRD          | Functional requirements specification      | [FRD.md](FRD.md) |
| PRD          | Business goals, user stories, and scope    | [PRD.md](../../PRD.md) |
| Roadmap      | Timeline, phasing, and dependencies        | [ROADMAP.md](../../ROADMAP.md) |
