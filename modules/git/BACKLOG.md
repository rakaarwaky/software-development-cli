# BACKLOG — Git Helper

## Progress Overview

The git helper feature is complete: `sdc git watchlist|checks|gate` reads/writes `~/develop/repo.json` (trailing-comma tolerant, keyed by repo name), wraps `gh pr checks` into a green/red/pending verdict, and wraps `gh pr view` into an author/merge verdict, wired on the AES 7-layer architecture through the `sdc` surface.

## Backlog Status

### FR-GIT-001: Watchlist read/write

| Aspect       | Detail                                                                 |
|--------------|------------------------------------------------------------------------|
| State        | Done                                                                   |
| Done         | `CapabilitiesGitWatchlist.watchlist()` lists/adds/removes `repo.json` entries (keyed by `name`) with a trailing-comma-tolerant loader and atomic save; schema aligned to the `repo.json` fields (name, path, url, branch, ci.yaml, mergify.yaml, release.yaml) — commit `5259502` |
| In Progress  | None                                                                   |
| Risk         | None                                                                   |
| Updated      | 2026-12-04                                                             |

### FR-GIT-002: GitHub PR checks verdict

| Aspect       | Detail                                                                 |
|--------------|------------------------------------------------------------------------|
| State        | Done                                                                   |
| Done         | `CapabilitiesGitGh.checks()` wraps `gh pr checks` into a green/red/pending verdict with ANSI stripping — commit `8604835` |
| In Progress  | None                                                                   |
| Risk         | None                                                                   |
| Updated      | 2026-12-01                                                             |

### FR-GIT-003: Author gate

| Aspect       | Detail                                                                 |
|--------------|------------------------------------------------------------------------|
| State        | Done                                                                   |
| Done         | `CapabilitiesGitGh.gate()` wraps `gh pr view` into an author/merge verdict with `--draft`/`--author` support — commit `8604835` |
| In Progress  | None                                                                   |
| Risk         | None                                                                   |
| Updated      | 2026-12-01                                                             |

## Reference

- [ARCHITECTURE.md](../../ARCHITECTURE.md)
- [FRD.md](FRD.md)
- [PRD.md](../../PRD.md)
- [ROADMAP.md](../../ROADMAP.md)
