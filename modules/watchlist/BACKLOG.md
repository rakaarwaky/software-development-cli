# BACKLOG — Watchlist Helper

## Progress Overview

The watchlist helper feature is complete: per-user repo watchlist read/write
(`list`, `add`, `remove`) against `~/develop/repo.json` with a
trailing-comma-tolerant loader and atomic save.

## Backlog Status

### FR-WATCH-001: Watchlist read/write

| Aspect       | Detail                                       |
|--------------|----------------------------------------------|
| State        | Done                                         |
| Done         | `capabilities_watchlist_{list,add,remove}.py` implement list/add/remove; `AgentWatchlist` routes by action; `WatchlistContainer` composition root wires all three capabilities |
| In Progress  | None                                         |
| Risk         | None                                         |
| Updated      | 2026-12-05                                   |

## Reference

- [ARCHITECTURE.md](../../ARCHITECTURE.md)
- [FRD.md](FRD.md)
- [PRD.md](../../PRD.md)
- [ROADMAP.md](../../ROADMAP.md)
