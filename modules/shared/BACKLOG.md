# BACKLOG — Shared

## Progress Overview

The shared layer is implemented: taxonomy and contract (ABC) modules for host, memory, planner, issue, worktree, watchlist, and orch, plus the sdc common utility (arg parsing, errors, paths, output).

## Backlog Status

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

### DT-ISSUE-001: Issue Contracts

| Aspect       | Detail                                       |
|--------------|----------------------------------------------|
| State        | Done                                         |
| Done         | `contract_issue_aggregate.py` defines `IIssueAggregate`; `contract_issue_protocol.py` defines `IIssueScanProtocol` and `IIssueOpenProtocol` |
| In Progress  | None                                         |
| Risk         | None                                         |
| Updated      | 2026-12-05                                   |

### DT-ISSUE-002: Issue Taxonomy

| Aspect       | Detail                                       |
|--------------|----------------------------------------------|
| State        | Done                                         |
| Done         | `taxonomy_issue_request.py` defines `IssueRequest`, `IssueResult`, `IssueContext`; `taxonomy_issue_vo.py` and `taxonomy_issue_constant.py` hold issue VOs and constants |
| In Progress  | None                                         |
| Risk         | None                                         |
| Updated      | 2026-12-05                                   |

### DT-WATCH-001: Watchlist Contracts

| Aspect       | Detail                                       |
|--------------|----------------------------------------------|
| State        | Done                                         |
| Done         | `contract_watchlist_aggregate.py` defines `IWatchlistAggregate`; `contract_watchlist_protocol.py` defines `IWatchlistListProtocol`, `IWatchlistAddProtocol`, `IWatchlistRemoveProtocol` |
| In Progress  | None                                         |
| Risk         | None                                         |
| Updated      | 2026-12-05                                   |

### DT-WATCH-002: Watchlist Taxonomy

| Aspect       | Detail                                       |
|--------------|----------------------------------------------|
| State        | Done                                         |
| Done         | `taxonomy_watchlist_vo.py` defines `WatchlistRequest` and `WatchlistResult`; `taxonomy_watchlist_constant.py` holds watchlist constants |
| In Progress  | None                                         |
| Risk         | None                                         |
| Updated      | 2026-12-05                                   |

### DT-WATCH-003: Watchlist Utility

| Aspect       | Detail                                       |
|--------------|----------------------------------------------|
| State        | Done                                         |
| Done         | `utility_watchlist_helper.py` provides trailing-comma-tolerant JSON load, atomic save, and repo.json path resolution |
| In Progress  | None                                         |
| Risk         | None                                         |
| Updated      | 2026-12-05                                   |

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
| Done         | `taxonomy_sdc_error.py` defines all sdc error types: `SdcError`, `WorkspaceIdError`, `LockTimeoutError`, `SpecError`, `MemoryHelperError`, `HostError`, `PlanValidationError`, `PlanUsageError`, `PlanParseError`, `PlanNotWiredError`, `IssueError`, `IssueUsageError`, `IssueNotWiredError`, `WorktreeError`, `WorktreeUsageError`, `WorktreeSpecError`, `WorktreeNotWiredError`, `WatchlistError`, `WatchlistUsageError`, `OrchError`, `OrchUsageError`, `OrchNotWiredError` |
| In Progress  | None                                         |
| Risk         | None                                         |
| Updated      | 2026-12-05                                   |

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
