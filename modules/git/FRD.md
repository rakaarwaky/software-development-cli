# FRD — Git Helper

## Feature Overview

```text
[Surface] --> [AgentGit] --> [CapabilitiesGitWatchlist / CapabilitiesGitGh]
[Surface] --> [utility_git_helper] (shared stateless logic)
[AgentGit] --> [IGitAggregate] (contract)
[CapabilitiesGitWatchlist] --> [IGitWatchlistProtocol] (contract)
[CapabilitiesGitGh] --> [IGitGhChecksProtocol] (contract)
[CapabilitiesGitGh] --> [IGitGhGateProtocol] (contract)
```

The **Git Helper** feature provides repo/GitHub awareness as a sibling of the host helper. It exposes three caller-observable behaviours through `sdc git`: reading and writing the per-user repo watchlist `~/develop/repo.json` (`watchlist`), wrapping `gh pr checks` into a green/red/pending verdict (`checks`), and wrapping `gh pr view` into an author/merge verdict (`gate`).

The watchlist loader tolerates the trailing commas the live `repo.json` carries (strict JSON rejects them; a fallback strips `,<close>` pairs and retries). The `gh` runner strips ANSI color escapes from `gh --json` output before parsing, because `gh` colorizes its JSON payload even when stdout is not a TTY.

The watchlist is keyed by repo `name` and carries the fields that live in `repo.json`: `name`, `path`, `url`, `branch`, `ci.yaml`, `mergify.yaml`, and `release.yaml`. It supports `list` (full array), `add` (append-or-return entry), and `remove` (drop the matching entry) actions; there is no `get` action.

Capabilities are injected into the agent via `AgentGit.create(watchlist_cap=..., checks_cap=..., gate_cap=...)`. Each verb follows the sdc exit-code contract (0 success, 1 classified runtime, 2 usage, 3 timeout, 4 spec/parse) and emits a JSON error object `{"error": "<message>", "class": "<error-class>"}` to stderr on a classified failure.

## Functional Requirements

### FR-GIT-001: Watchlist read/write

**Description:**
The feature shall list, add, or remove entries in the per-user repo watchlist `~/develop/repo.json`, keyed by repo `name`. The file is loaded with a trailing-comma-tolerant parser and saved atomically (temp file + rename). Entries carry the fields that live in `repo.json`: `name`, `path`, `url`, `branch`, `ci.yaml`, `mergify.yaml`, and `release.yaml`.

#### Business Logic
- `list` returns the full `repos` array.
- `add` appends an entry (`name`, `path`, `url`, `branch`, `ci.yaml`, `mergify.yaml`, `release.yaml`) when missing; an existing entry (matched by `name`) is returned unchanged.
- `remove` drops the entry matching `name`; a missing entry raises `GitError`.
- The loader tries a strict JSON parse first; on failure it strips `,<close>` pairs and retries; if that still fails it raises `GitError` with the verbatim error.
- A missing `repo.json` raises `GitError`.
- An unknown action raises `GitUsageError` (exit code 2).

#### Edge Cases
- Trailing comma before `}` or `]` → loaded via the fallback parser.
- `remove` of an absent entry → `GitError` (exit code 1), file unchanged.
- `add` of an existing entry (matched by `name`) → no duplicate appended; the existing entry is returned.

#### Technical Specification
| Aspect | Detail |
|--------|--------|
| **Input** | `action` (`list`/`add`/`remove`), `name`, `path`, `url`, `branch`, `ci_yaml`, `mergify_yaml`, `release_yaml`; source: CLI `sdc git watchlist ...` |
| **Output** | JSON object to stdout: `{action, repos}` on `list`, `{action, entry}` on `add`, `{action, removed}` on `remove` |
| **Protocol** | `IGitWatchlistProtocol` |
| **Method** | `watchlist(request)` |
| **Event** | none |
| **Error** | `GitError` (exit 1) for missing/invalid `repo.json` or missing remove target; `GitUsageError` (exit 2) for unknown action |

#### Test
| Context | When Action | Then Observable Result |
|---------|-------------|------------------------|
| Two entries present | `sdc git watchlist list` | JSON `{action: "list", repos: [...]}` with 2 entries; exit 0 |
| New entry | `sdc git watchlist add --name n --path p --url u --branch b --ci-yaml c --mergify-yaml m --release-yaml r` | Entry appended; JSON `{action: "add", entry: {...}}`; exit 0 |
| Existing entry | `sdc git watchlist add --name n` (existing by `name`) | Entry returned unchanged; no duplicate; exit 0 |
| Entry present | `sdc git watchlist remove --name n` | Entry dropped; JSON `{action: "remove", removed: true}`; exit 0 |
| Trailing-comma file | `sdc git watchlist list` | Loaded via fallback; exit 0 |
| No repo.json | `sdc git watchlist list` | JSON error to stderr; exit 1 |

#### Metric
| Target Metric | Value |
|---------------|-------|
| Watchlist exit-code correctness | 100% |
| Trailing-comma tolerance | 100% of live-file shapes load |

### FR-GIT-002: GitHub PR checks verdict

**Description:**
The feature shall wrap `gh pr view <n> -R <repo> --json statusCheckRollup` into a green/red/pending verdict. A PR is green when every completed entry has a passing conclusion (`SUCCESS`, `NEUTRAL`, `SKIPPED`) and none are pending; red when any completed entry has a failing conclusion; pending when any entry is `QUEUED`/`IN_PROGRESS`.

#### Business Logic
- ANSI color escapes are stripped from `gh` output before parsing.
- Empty output → red.
- A non-zero `gh` return code raises `GitError` (exit 1).
- Unparseable output raises `GitParseError` (exit 4).
- Output is a compact JSON object `{state, green, rollup, per_check}` to stdout; exit 0 green, 1 red or pending.

#### Edge Cases
- No checks configured (empty rollup) → green.
- `gh` executable missing → `GitError`.

#### Technical Specification
| Aspect | Detail |
|--------|--------|
| **Input** | `pr` (int), `repo` (`owner/repo` pin); source: CLI `sdc git checks --pr N [--repo R]` |
| **Output** | Compact JSON `{state, green, rollup, per_check}` to stdout |
| **Protocol** | `IGitGhChecksProtocol` |
| **Method** | `checks(request)` |
| **Event** | none |
| **Error** | `GitError` (exit 1) on gh failure; `GitParseError` (exit 4) on unparseable output |

#### Test
| Context | When Action | Then Observable Result |
|---------|-------------|------------------------|
| All checks passing | `sdc git checks --pr 42` | JSON `{state: "green", green: true}`; exit 0 |
| A failing check | `sdc git checks --pr 42` | JSON `{state: "red", green: false}`; exit 1 |
| A queued check | `sdc git checks --pr 42` | JSON `{state: "pending"}`; exit 1 |
| gh returns non-zero | `sdc git checks --pr 42` | JSON error to stderr; exit 1 |

#### Metric
| Target Metric | Value |
|---------------|-------|
| Verdict correctness | 100% |
| ANSI-strip reliability | 100% of colorized payloads parse |

### FR-GIT-003: Author gate

**Description:**
The feature shall wrap `gh pr view <n> -R <repo> --json author[,isDraft]` into an author/merge verdict. The gate passes (exit 0) when the PR author matches the expected login (default `rakaarwaky`, override with `--author`); with `--draft` it additionally requires the PR to be a draft.

#### Business Logic
- A matching author → `ok=true`, prints `OK: author=<login>`.
- A mismatched author → `ok=false`, prints `REFUSED: author=<login>`, exit 1.
- `--draft` on a non-draft PR → `ok=false`, prints `REFUSED: PR <n> is not a draft`, exit 1.
- Empty output → `ok=false`, `REFUSED: no PR data`.
- A non-zero `gh` return code raises `GitError` (exit 1); unparseable output raises `GitParseError` (exit 4).

#### Edge Cases
- `--author` overrides the default expected login.
- Without `--draft` the gate applies to any open PR.

#### Technical Specification
| Aspect | Detail |
|--------|--------|
| **Input** | `pr` (int), `repo` pin, `draft` (bool), `author` (str); source: CLI `sdc git gate --pr N [--repo R] [--draft] [--author A]` |
| **Output** | `OK: author=<login>` or `REFUSED: <reason>` to stdout |
| **Protocol** | `IGitGhGateProtocol` |
| **Method** | `gate(request)` |
| **Event** | none |
| **Error** | `GitError` (exit 1) on gh failure; `GitParseError` (exit 4) on unparseable output |

#### Test
| Context | When Action | Then Observable Result |
|---------|-------------|------------------------|
| Author matches | `sdc git gate --pr 42` | `OK: author=rakaarwaky`; exit 0 |
| Author differs | `sdc git gate --pr 42` | `REFUSED: author=stranger`; exit 1 |
| Draft gate, non-draft PR | `sdc git gate --pr 42 --draft` | `REFUSED: PR 42 is not a draft`; exit 1 |
| gh returns non-zero | `sdc git gate --pr 42` | JSON error to stderr; exit 1 |

#### Metric
| Target Metric | Value |
|---------------|-------|
| Gate verdict correctness | 100% |
| Author-match accuracy | 100% |

## Public Interface

| Aspect     | Detail            |
|------------|-------------------|
| Agent      | `AgentGit`        |
| Aggregate  | `IGitAggregate`   |
| Protocols  | `IGitWatchlistProtocol`, `IGitGhChecksProtocol`, `IGitGhGateProtocol` |
| Method     | `dispatch(request)` |
| Requests   | `GitWatchlistRequest`, `GitChecksRequest`, `GitGateRequest` |
| Responses  | `GitWatchlistResult`, `GitChecksResult`, `GitGateResult` |

## Reference

| Artifact     | Purpose                                         | Link |
|--------------|-------------------------------------------------|------|
| PRD          | Business goals, user stories, and scope         | [PRD.md](../../PRD.md) |
| Backlog      | Task tracking, epics, and implementation status | [BACKLOG.md](BACKLOG.md) |
| Roadmap      | Timeline, phasing, and dependencies             | [ROADMAP.md](../../ROADMAP.md) |
| Architecture | System boundaries, tech stack, and infra        | [ARCHITECTURE.md](../../ARCHITECTURE.md) |