# FRD — Watchlist Helper

## Feature Overview

```text
[Surface] --> [AgentWatchlist] --> [CapabilitiesWatchlistList / CapabilitiesWatchlistAdd / CapabilitiesWatchlistRemove]
[Surface] --> [utility_watchlist_helper] (shared stateless logic)
[AgentWatchlist] --> [IWatchlistAggregate] (contract)
[CapabilitiesWatchlistList] --> [IWatchlistListProtocol] (contract)
[CapabilitiesWatchlistAdd] --> [IWatchlistAddProtocol] (contract)
[CapabilitiesWatchlistRemove] --> [IWatchlistRemoveProtocol] (contract)
```

The **Watchlist Helper** feature provides per-user repo watchlist read/write
as a sibling of the host helper. It exposes one caller-observable behaviour
through `sdc watchlist <list|add|remove>`: reading and writing the
per-user repo watchlist `~/develop/repo.json`.

The watchlist loader tolerates the trailing commas the live `repo.json`
carries (strict JSON rejects them; a fallback strips `,<close>` pairs and
retries). Saves are atomic (temp file + rename).

Capabilities are injected into the agent via
`AgentWatchlist(list_cap=..., add_cap=..., remove_cap=...)`. Each verb
follows the sdc exit-code contract (0 success, 1 classified runtime,
2 usage) and emits a JSON error object `{"error": "<message>", "class":
"<error-class>"}` to stderr on a classified failure.

## Functional Requirements

### FR-WATCH-001: Watchlist read/write

**Description:**
The feature shall list, add, or remove entries in the per-user repo
watchlist `~/develop/repo.json`. The file is loaded with a
trailing-comma-tolerant parser and saved atomically (temp file + rename).

#### Business Logic
- `list` returns the full `repos` array; `list --repo R` returns only the
  entry matching repo name `R` (empty array when no match).
- `add` merges the provided fields into the entry matching `name`; when no
  entry exists, a new one is created. Unspecified fields are preserved.
- `remove` drops the entry matching `name`; a missing entry is a no-op
  (`removed=False`, exit 0), consistent with the host cleanup convention.
- The loader tries a strict JSON parse first; on failure it strips
  `,<close>` pairs and retries; if that still fails it raises
  `WatchlistError` with the verbatim error.
- A missing `repo.json` raises `WatchlistError`.
- An unknown action raises `WatchlistUsageError` (exit code 2).

#### Edge Cases
- Trailing comma before `}` or `]` → loaded via the fallback parser.
- `remove` of an absent entry → no-op, exit 0 (`removed: false`), file unchanged.
- `add` of an existing entry → no duplicate appended.
- Missing `repo.json` → `WatchlistError` (exit code 1).

#### Technical Specification
| Aspect | Detail |
|--------|--------|
| **Input** | `action` (`list`/`add`/`remove`); `list`: `repo` optional filter; `add`: `name` required, `path`/`url`/`branch`/`ci_yaml`/`mergify_yaml`/`release_yaml` optional; `remove`: `name` required; source: CLI `sdc watchlist <action> [flags]` |
| **Output** | JSON object to stdout: `{action: "list", repos: [...]}` on `list`, `{action: "add", entry: {...}}` on `add`, `{action: "remove", removed: true}` on `remove` |
| **Protocol** | `IWatchlistListProtocol`, `IWatchlistAddProtocol`, `IWatchlistRemoveProtocol` |
| **Method** | `list_(request)`, `add(request)`, `remove(request)` |
| **Event** | none |
| **Error** | `WatchlistError` (exit 1) for missing/invalid `repo.json`; `WatchlistUsageError` (exit 2) for unknown action |

#### Test
| Context | When Action | Then Observable Result |
|---------|-------------|------------------------|
| Two entries present | `sdc watchlist list` | JSON `{action: "list", repos: [...]}` with 2 entries; exit 0 |
| Filtered entry | `sdc watchlist list --repo my-repo` | JSON `{action: "list", repos: [my-repo]}` with 1 entry; exit 0 |
| No filter match | `sdc watchlist list --repo nope` | JSON `{action: "list", repos: []}` with 0 entries; exit 0 |
| New entry | `sdc watchlist add --name n --path p --url u --branch b --ci-yaml need-setup --mergify-yaml need-setup --release-yaml need-setup` | Entry created with all fields; JSON `{action: "add", entry: {...}}`; exit 0 |
| Existing entry, partial update | `sdc watchlist add --name n --release-yaml ready` | Entry merged: `release.yaml` updated, other fields preserved; exit 0 |
| Entry present | `sdc watchlist remove --name n` | Entry dropped; JSON `{action: "remove", removed: true}`; exit 0 |
| Entry absent | `sdc watchlist remove --name n` | No-op; JSON `{action: "remove", removed: false}`; exit 0 |
| Trailing-comma file | `sdc watchlist list` | Loaded via fallback; exit 0 |
| No repo.json | `sdc watchlist list` | JSON error to stderr; exit 1 |
| Unknown action | `sdc watchlist bogus` | JSON error to stderr; exit 2 |

#### Metric
| Target Metric | Value |
|---------------|-------|
| Watchlist exit-code correctness | 100% |
| Trailing-comma tolerance | 100% of live-file shapes load |

## Public Interface

| Aspect     | Detail            |
|------------|-------------------|
| Agent      | `AgentWatchlist`  |
| Aggregate  | `IWatchlistAggregate` |
| Protocols  | `IWatchlistListProtocol`, `IWatchlistAddProtocol`, `IWatchlistRemoveProtocol` |
| Method     | `dispatch(request)` |
| Requests   | `WatchlistRequest` |
| Responses  | `WatchlistResult`  |

## Reference

| Artifact     | Purpose                                         | Link |
|--------------|-------------------------------------------------|------|
| PRD          | Business goals, user stories, and scope         | [PRD.md](../../PRD.md) |
| Backlog      | Task tracking, epics, and implementation status | [BACKLOG.md](BACKLOG.md) |
| Roadmap      | Timeline, phasing, and dependencies             | [ROADMAP.md](../../ROADMAP.md) |
| Architecture | System boundaries, tech stack, and infra        | [ARCHITECTURE.md](../../ARCHITECTURE.md) |
