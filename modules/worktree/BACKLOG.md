# BACKLOG — Worktree Manager

## Progress Overview

The native worktree manager is implemented: `git worktree add/remove/list
--porcelain` plus a JSON manifest under `~/develop/worktrees/<repo>/worktrees/` are
exposed as `sdc worktree <command>` subcommands over the `WorktreeAgent`
aggregate. No Orca binary is required.

## Backlog Status

### FR-WORKTREE-001: Git worktree subprocess operations

| Aspect       | Detail                                       |
|--------------|----------------------------------------------|
| State        | Done                                         |
| Done         | `capabilities_worktree_git.py` wraps git worktree add/remove/list --porcelain and the git-cwd probe |
| In Progress  | None                                         |
| Risk         | None                                         |
| Updated      | 2026-11-30                                   |

### FR-WORKTREE-002: JSON manifest store and status transitions

| Aspect       | Detail                                       |
|--------------|----------------------------------------------|
| State        | Done                                         |
| Done         | `capabilities_worktree_manifest.py` reads/writes the manifest and applies active/idle transitions |
| In Progress  | None                                         |
| Risk         | None                                         |
| Updated      | 2026-11-30                                   |

### FR-WORKTREE-003: Repo slug resolution (remote name, folder fallback)

| Aspect       | Detail                                       |
|--------------|----------------------------------------------|
| State        | Done                                         |
| Done         | `WorktreeAgent._resolve_repo` and `CapabilitiesWorktreeGit` use `shared.utility_sdc_common.repo_slug` (origin remote name, toplevel dir fallback); removed the folder-name-only `repo_slug_from_path` helper |
| In Progress  | None                                         |
| Risk         | None                                         |
| Updated      | 2026-12-04                                   |

## Reference

- [ARCHITECTURE.md](../../ARCHITECTURE.md)
- [FRD.md](FRD.md)
- [PRD.md](../../PRD.md)
- [ROADMAP.md](../../ROADMAP.md)
