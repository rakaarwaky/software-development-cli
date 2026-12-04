# DATA — Shared Kernel

## Data Overview

The shared kernel provides taxonomy constants, error types, value objects, and stateless utilities consumed by all feature modules (cli, host, memory, planner). These data shapes define the contracts that every capability implements and the error taxonomy the CLI surface uses to classify failures.

## Data Requirements

### DT-SDC-001: Taxonomy Constants

| Aspect | Detail |
|--------|--------|
| Type | `taxonomy_sdc_constant.py` |
| Content | Artifact root paths, memory file config, naming patterns, exit codes |
| Consumers | All feature modules (host, memory, planner, cli) |

### DT-SDC-002: Taxonomy Errors

| Aspect | Detail |
|--------|--------|
| Type | `taxonomy_sdc_error.py` |
| Content | `SdcError`, `WorkspaceIdError`, `LockTimeoutError`, `SpecError`, `MemoryHelperError`, `HostError`, `PlanValidationError`, `PlanUsageError` |
| Consumers | All feature modules |

### DT-SDC-003: Taxonomy VOs

| Aspect | Detail |
|--------|--------|
| Type | `taxonomy_sdc_vo.py` |
| Content | `HostSetup`, `Pattern`, `RecentRun`, `PrEntry`, `PlanReport` |
| Consumers | All feature modules |

### DT-SDC-004: Common Utilities

| Aspect | Detail |
|--------|--------|
| Type | `utility_sdc_common.py` |
| Content | `resolve_python`, `slugify`, `repo_slug`, `canonicalize_remote`, `sanitize_one_line`, `normalize`, `git_output` |
| Consumers | All feature modules |

### DT-HOST-001: Host Contracts

| Aspect | Detail |
|--------|--------|
| Type | `contract_host_aggregate.py` |
| Content | `IHostAggregate` ABC |
| Consumers | `cli` module (HostHelper), `cli` surface |

### DT-MEM-001: Memory Contracts

| Aspect | Detail |
|--------|--------|
| Type | `contract_memory_aggregate.py` |
| Content | `IMemoryAggregate` ABC |
| Consumers | `memory` module (MemoryStore), `cli` surface |

### DT-PLAN-001: Planner Contracts

| Aspect | Detail |
|--------|--------|
| Type | `contract_planner_aggregate.py` |
| Content | `IPlanAggregate` ABC |
| Consumers | `planner` module (PlanValidator), `cli` surface |

### DT-WORKTREE-001: Worktree Taxonomy

| Aspect | Detail |
|--------|--------|
| Type | `taxonomy_worktree_request.py` |
| Content | `WorktreeRequest`, `WorktreeResult` VOs |
| Consumers | `worktree` module (WorktreeAgent), `cli` surface |

### DT-WORKTREE-002: Worktree Contracts

| Aspect | Detail |
|--------|--------|
| Type | `contract_worktree_aggregate.py` |
| Content | `IWorktreeAggregate` ABC |
| Consumers | `worktree` module (WorktreeAgent), `cli` surface |

### DT-WORKTREE-003: Worktree Protocol Contracts

| Aspect | Detail |
|--------|--------|
| Type | `contract_worktree_protocol.py` |
| Content | `IWorktreeGitProtocol`, `IWorktreeManifestProtocol` ABCs |
| Consumers | `worktree` capabilities |

### DT-WORKTREE-004: Worktree Utility

| Aspect | Detail |
|--------|--------|
| Type | `utility_worktree_helper.py` |
| Content | Manifest path resolution, JSON read/write, status transitions, git worktree wrappers |
| Consumers | `worktree` capabilities |

### DT-WORKTREE-005: Worktree Error Types

| Aspect | Detail |
|--------|--------|
| Type | `taxonomy_sdc_error.py` (worktree section) |
| Content | `WorktreeError`, `WorktreeUsageError`, `WorktreeSpecError`, `WorktreeNotWiredError` |
| Consumers | All worktree modules, `cli` surface |

### DT-GIT-001: Git Contracts

| Aspect | Detail |
|--------|--------|
| Type | `contract_git_aggregate.py`, `contract_git_protocol.py` |
| Content | `IGitAggregate` ABC; `IGitWatchlistProtocol`, `IGitGhChecksProtocol`, `IGitGhGateProtocol` |
| Consumers | `git` module (AgentGit), `cli` surface |

### DT-GIT-002: Git Taxonomy

| Aspect | Detail |
|--------|--------|
| Type | `taxonomy_git_request.py`, `taxonomy_git_constant.py` |
| Content | `GitWatchlistRequest/Result`, `GitChecksRequest/Result`, `GitGateRequest/Result`; watchlist/check constants |
| Consumers | `git` module, `cli` surface |

### DT-GIT-003: Git Utilities

| Aspect | Detail |
|--------|--------|
| Type | `utility_git_helper.py` |
| Content | `gh_run`, `strip_ansi`, `load_watchlist`, `save_watchlist`, `watchlist_path` |
| Consumers | `git` capabilities |

## Reference

- [PRD.md](../../PRD.md)
- [BACKLOG.md](BACKLOG.md)
- [ROADMAP.md](../../ROADMAP.md)
- [ARCHITECTURE.md](../../ARCHITECTURE.md)
