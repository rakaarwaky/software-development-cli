# BACKLOG — Watchlist Helper

## Progress Overview

The watchlist helper feature is complete: per-user repo watchlist read/write
(`list`, `add`, `remove`) against `~/develop/repo.json` with a
trailing-comma-tolerant loader and atomic save. `list` accepts an optional
`--repo R` filter to return a single entry by repo name.

## Backlog Status

### FR-WATCH-001: Watchlist read/write

| Aspect       | Detail                                       |
|--------------|----------------------------------------------|
| State        | Done                                         |
| Done         | `capabilities_watchlist_{list,add,remove}.py` implement list/add/remove; `AgentWatchlist` routes by action; `WatchlistContainer` composition root wires all three capabilities; `list` filters by `repo` name via `WatchlistRequest.repo` |
| In Progress  | None                                         |
| Risk         | None                                         |
| Updated      | 2026-12-06                                   |

## Reference

- [ARCHITECTURE.md](../../ARCHITECTURE.md)
- [FRD.md](FRD.md)
- [PRD.md](../../PRD.md)
- [ROADMAP.md](../../ROADMAP.md)
