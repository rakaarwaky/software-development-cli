# BACKLOG — Git Helper

## Progress Overview

The git helper feature is complete: `sdc git watchlist|checks|gate` reads/writes `~/develop/repo.json` (trailing-comma tolerant), wraps `gh pr checks` into a green/red/pending verdict, and wraps `gh pr view` into an author/merge verdict, wired on the AES 7-layer architecture through the `sdc` surface.

## Backlog Status

### FR-GIT-001: Watchlist read/write

| Aspect       | Detail                                                                 |
|--------------|------------------------------------------------------------------------|
| State        | Done                                                                   |
| Done         | `CapabilitiesGitWatchlist.watchlist()` lists/gets/adds/removes `repo.json` entries with a trailing-comma-tolerant loader and atomic save |
| In Progress  | None                                                                   |
| Risk         | None                                                                   |
| Updated      | 2026-11-30                                                             |

### FR-GIT-002: GitHub PR checks verdict

| Aspect       | Detail                                                                 |
|--------------|------------------------------------------------------------------------|
| State        | Done                                                                   |
| Done         | `CapabilitiesGitGh.checks()` wraps `gh pr checks` into a green/red/pending verdict with ANSI stripping |
| In Progress  | None                                                                   |
| Risk         | None                                                                   |
| Updated      | 2026-11-30                                                             |

### FR-GIT-003: Author gate

| Aspect       | Detail                                                                 |
|--------------|------------------------------------------------------------------------|
| State        | Done                                                                   |
| Done         | `CapabilitiesGitGh.gate()` wraps `gh pr view` into an author/merge verdict with `--draft`/`--author` support |
| In Progress  | None                                                                   |
| Risk         | None                                                                   |
| Updated      | 2026-11-30                                                             |

## Reference

- [ARCHITECTURE.md](../../ARCHITECTURE.md)
- [FRD.md](FRD.md)
- [PRD.md](../../PRD.md)
- [ROADMAP.md](../../ROADMAP.md)