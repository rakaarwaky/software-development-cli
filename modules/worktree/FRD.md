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
`created_at`). No Orca binary is required. The surface exposes four verbs —
`create`, `rm`, `ls`, and `git-cwd` — over the `WorktreeAgent`
aggregate. `create` is idempotent: if the manifest for `(repo, name)` already
exists, it returns the existing manifest without touching git.

## Functional Requirements

### FR-WORKTREE-001: Git worktree subprocess operations

**Description:**
The feature shall run `git worktree add`, `git worktree remove`, and
`git worktree list --porcelain` as stdlib subprocess calls, and shall probe
the current git working tree (toplevel, repo slug, branch) for the `git-cwd`
verb.

#### Business Logic
- `git-cwd` resolves the current working tree via `git rev-parse --show-toplevel` and `git rev-parse --abbrev-ref HEAD`, returning `{toplevel, repo, branch}`. The `repo` field is the repository slug: the `origin` remote repository name when an origin remote is configured, falling back to the git toplevel directory name otherwise (see FR-WORKTREE-003).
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
| **Input** | `action` (`git-cwd`/`add`/`remove`/`list`), `path`, `branch`, `base_branch`, `force`; source: CLI flags (`create` exposes `--name`, `--repo`, `--base-branch`; `branch`, `parent`, `force` are derived by the orchestrator) |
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

### FR-WORKTREE-003: Repo slug resolution (remote name, folder fallback)

**Description:**
When `create` and `rm` are invoked without an explicit `--repo`,
the feature shall resolve the repository slug from the `origin` remote
repository name, falling back to the git toplevel directory name when no
origin remote is configured. This mirrors the host layer's slug resolution
(`shared.utility_sdc_common.repo_slug`) so worktrees land under
`~/develop/worktrees/<repo-name>/` using the GitHub repository name rather
than the local folder name.

#### Business Logic
- `repo` defaults to the `origin` remote repository name (`.git` suffix and
  path components stripped, slugified) when `git remote get-url origin`
  succeeds.
- When no origin remote is configured or the URL yields an empty slug, the
  slug falls back to the slugified name of the git toplevel directory.
- The resolved slug is used as the `repo` field, the manifest directory, and
  the `parent` field in the worktree path `~/develop/worktrees/<repo>/<name>`.
- An explicit `--repo` flag always wins over the derived slug.

#### Edge Cases
- A git toplevel whose directory name differs from the remote repository
  name (e.g. a checkout nested at `.../tools`) resolves to the remote name,
  not the folder name.
- A repository with no origin remote resolves to the toplevel directory name.

#### Technical Specification
| Aspect | Detail |
|--------|--------|
| **Input** | `repo` (empty by default); source: CLI `--repo` flag, otherwise the shared-kernel resolver `shared.utility_sdc_common.repo_slug` (origin remote name, toplevel dir fallback) |
| **Output** | The resolved repository slug, used as the manifest `repo`/`parent` field and the `~/develop/worktrees/<repo>/<name>` path |
| **Protocol** | `ICapabilitiesProtocol` (create/rm/ls); `IWorktreeGitProtocol` (git-cwd) |
| **Method** | `repo_slug()` |
| **Event** | `worktree_git_mutated` |
| **Error** | `WorktreeError` when not inside a git repository or the slug cannot be derived |

#### Test
| Context | When Action | Then Observable Result |
|---------|-------------|------------------------|
| Checkout nested at `.../tools` with origin `github.com/owner/software-development-cli` | Call `create --name x` without `--repo` | Manifest `repo` and path use `software-development-cli`, not `tools` |
| Local repo with no origin remote, toplevel dir `my-repo` | Call `git-cwd` | `repo` is `my-repo` |

#### Metric
| Target Metric | Value |
|---------------|-------|
| Slug source priority | 100% of slugs prefer the remote name over the folder name |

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