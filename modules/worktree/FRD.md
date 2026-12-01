# FRD — Worktree Manager

## Feature Overview

```text
[Surface] --> [WorktreeAgent] --> [CapabilitiesWorktreeGit / CapabilitiesWorktreeManifest]
[Surface] --> [utility_worktree_helper] (shared stateless logic)
[WorktreeAgent] --> [IWorktreeAggregate] (contract)
[CapabilitiesWorktreeGit] --> [IWorktreeGitProtocol] (contract)
[CapabilitiesWorktreeManifest] --> [IWorktreeManifestProtocol] (contract)
```

The **Worktree Manager** feature is the native, stdlib-only replacement for
Orca's worktree catalog. It drives `git worktree add/remove/list --porcelain`
directly and persists a JSON manifest per worktree under
`~/develop/worktrees/<repo>/worktrees/<name>.json` carrying the fields the skills read
(`name`, `repo`, `path`, `branch`, `base_branch`, `parent`, `status`,
`created_at`). No Orca binary is required. The surface exposes five verbs —
`create`, `rm`, `ls`, `ensure`, and `git-cwd` — over the `WorktreeAgent`
aggregate.

## Functional Requirements

### FR-WORKTREE-001: Git worktree subprocess operations

**Description:**
The feature shall run `git worktree add`, `git worktree remove`, and
`git worktree list --porcelain` as stdlib subprocess calls, and shall probe
the current git working tree (toplevel, repo slug, branch) for the `git-cwd`
verb.

#### Business Logic
- `git-cwd` resolves the current working tree via `git rev-parse --show-toplevel` and `git rev-parse --abbrev-ref HEAD`, returning `{toplevel, repo, branch}`.
- `add` runs `git worktree add [-b <branch> <base_branch>] <path>`, passing `--force` when requested.
- `remove` runs `git worktree remove [--force] <path>`.
- `list` parses `git worktree list --porcelain` into a list of `{worktree, branch, head, bare, detached}` dicts.
- A non-zero git exit raises `WorktreeError` carrying the git stderr detail.

#### Edge Cases
- When the current directory is not inside a git repository, `git-cwd` raises `WorktreeError("not inside a git repository")`.
- A missing git executable raises `WorktreeError("git executable not found on PATH")`.
- A git command that exceeds the timeout raises `WorktreeError("git command timed out")`.
- An unknown git sub-action raises `WorktreeUsageError`.

#### Technical Specification
| Aspect | Detail |
|--------|--------|
| **Input** | `action` (`git-cwd`/`add`/`remove`/`list`), `path`, `branch`, `base_branch`, `force`; source: CLI flags (`create` exposes only `--name`; `repo`, `branch`, `parent`, `base_branch`, `force` are derived by the orchestrator) |
| **Output** | JSON object (`{toplevel, repo, branch}` for git-cwd; `{worktrees, count}` for list) written to stdout |
| **Protocol** | `IWorktreeGitProtocol` |
| **Method** | `git(request)` |
| **Event** | `worktree_git_mutated` |
| **Error** | `WorktreeError` on a git failure; `WorktreeUsageError` on an unknown action |

#### Test
| Context | When Action | Then Observable Result |
|---------|-------------|------------------------|
| Inside a git repository | Call git-cwd | `{toplevel, repo, branch}` JSON is produced; exit 0 |
| Not inside a git repository | Call git-cwd | `WorktreeError` is raised; no output |
| Valid repo, fresh path | Call add then list then remove | Worktree appears in the listing, then is removed |

#### Metric
| Target Metric | Value |
|---------------|-------|
| git-cwd correctness | 100% of the toplevel/repo/branch fields resolved |

### FR-WORKTREE-002: JSON manifest store and status transitions

**Description:**
The feature shall read and write a per-worktree JSON manifest at
`~/develop/worktrees/<repo>/worktrees/<name>.json` and apply `active`/`idle` status
transitions, replacing Orca's catalog store for the fields the skills read.

#### Business Logic
- A manifest carries `name`, `repo`, `path`, `branch`, `base_branch`, `parent`, `status`, and `created_at`.
- `write` builds the manifest with a fresh UTC `created_at` and persists it atomically (mode `0o600`).
- `read` validates the required fields and the `status` value before returning the manifest.
- `set-status` transitions a manifest between `active` and `idle` and persists it.
- `remove` deletes the manifest file and returns the removed entry.
- `ls` lists every manifest under the catalog, optionally filtered by `--repo`.

#### Edge Cases
- A missing manifest raises `WorktreeSpecError("manifest not found")`.
- A malformed manifest (invalid JSON, non-object, missing field, bad status) raises `WorktreeSpecError`.
- An unknown manifest sub-action raises `WorktreeUsageError`.
- A manifest that fails validation during `ls` is skipped with a stderr note rather than aborting the listing.

#### Technical Specification
| Aspect | Detail |
|--------|--------|
| **Input** | `action` (`ls`/`write`/`read`/`remove`/`set-status`), `repo`, `name`, `path`, `branch`, `status`; source: CLI flags |
| **Output** | The manifest dict (write/read/remove/set-status) or `{worktrees, count}` (ls) written to stdout |
| **Protocol** | `IWorktreeManifestProtocol` |
| **Method** | `manifest(request)` |
| **Event** | `manifest_written` |
| **Error** | `WorktreeSpecError` on a missing/invalid manifest; `WorktreeUsageError` on an unknown action |

#### Test
| Context | When Action | Then Observable Result |
|---------|-------------|------------------------|
| Fresh catalog root | Call write then read | The manifest round-trips with all fields and a `created_at` timestamp |
| Existing manifest | Call set-status idle then active | The status transitions and persists |
| Missing manifest | Call read | `WorktreeSpecError` is raised |
| Two repos with manifests | Call ls filtered by repo | Only that repo's manifests are listed |

#### Metric
| Target Metric | Value |
|---------------|-------|
| Manifest round-trip fidelity | 100% of fields preserved |

## Public Interface

| Aspect     | Detail            |
|------------|-------------------|
| Agent      | `WorktreeAgent`   |
| Aggregate  | `IWorktreeAggregate` |
| Method     | `execute(request)` |
| Request    | `WorktreeRequest` |
| Response   | `WorktreeResult`  |

## Reference

| Artifact     | Purpose                                         | Link |
|--------------|-------------------------------------------------|------|
| PRD          | Business goals, user stories, and scope         | [PRD.md](../../PRD.md) |
| Backlog      | Task tracking, epics, and implementation status | [BACKLOG.md](BACKLOG.md) |
| Roadmap      | Timeline, phasing, and dependencies             | [ROADMAP.md](../../ROADMAP.md) |
| Architecture | System boundaries, tech stack, and infra        | [ARCHITECTURE.md](../../ARCHITECTURE.md) |