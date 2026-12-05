# README — software-development-cli (`sdc`)

## Project Overview

`sdc` is a single stdlib-only Python CLI that consolidates the helper scripts
used by the `software-development` skills (`implement`, `planner`, `execute-plan`)
into one binary. It provides `sdc <subcommand>` dispatch to the host, memory,
planner, watchlist, issue, and worktree capabilities, so skill step files stay
thin and consistent.

## Prerequisites

- Python 3.9 or newer
- `uv` (Python package manager), confirmed with `uv --version`
- `bash` (for `scripts/install.sh`)
- `lint-arwaky-cli` and `mypy` for the quality gates (CI installs them; local runs need them on `PATH`)

## Quick Start

| Step | Action | Command |
|------|--------|---------|
| 1 | Verify prerequisites | `bash scripts/install.sh --check` |
| 2 | Install | `bash scripts/install.sh` (local XDG `~/.local/bin/sdc`) or `bash scripts/install.sh --global` (system-wide, needs sudo) |
| 3 | Host setup | `sdc host setup --subdir <implement|plan|execute|debug|deep-review|deep-clean|dogfood|issue-worker|issue|pr-babysit|grill>` |
| 4 | Memory path | `sdc memory path` |
| 5 | Memory update | `echo '{"patterns":[...]}' \| sdc memory update [--file <path>]` |
| 6 | Memory top | `sdc memory top [--n N] [--category NAME]` |
| 7 | Validate plan | `sdc validate-plan <plan-doc-path>` |
| 8 | Watchlist | `sdc watchlist <list|add|remove> [--name N] [--path P] [--url U] [--branch B] [--ci-yaml Y] [--mergify-yaml M] [--release-yaml R]` |
| 9 | Issue worker | `sdc issue --path <repo> <scan\|run\|validate\|cache\|ledger> [--dry-run]` |
| 10 | Worktree manager | `sdc worktree <create|rm|ls|ensure|git-cwd> [flags]` |

### `sdc host <setup|cleanup>`

- `setup --subdir <implement|plan|execute|debug|deep-review|deep-clean|dogfood|issue-worker|issue|pr-babysit|grill>`: Resolves the git repo slug and creates `~/develop/<repo-slug>/<subdir>/<run_id>/`, then prints JSON `{python, scratch_dir, run_id}`.
- `cleanup <paths...>`: Unlinks/removes each path under `~/develop`; missing paths are skipped.

### `sdc memory <path|read|update|top>`

- `path`: Print the memory file path for this workspace.
- `read`: Print the memory file contents (empty if missing).
- `update [--file <path>]`: Merge a JSON spec from stdin (or `--file`) into the memory file under an exclusive lock. The spec accepts `patterns` and an optional `run` object; `run.workflow` records the originating skill (`impl`/`exec`/`plan`/`grill`) as a `- **Workflow**:` body line.
- `top [--n N] [--category NAME]`: Print the top N common issue patterns as JSON (`patterns` sorted count-desc, `total`, `exists`), optionally filtered by category (case-insensitive). Read-only.

### `sdc validate-plan <plan-doc-path>`

Validates the `## PR Plan` section of a plan document: parses PR entries, validates the dependency DAG (unique IDs, valid references, no cycles), computes level assignments, and reports max parallelism as JSON.

### `sdc watchlist <list|add|remove>`

Repo watchlist, sibling of the host helper.

- `list`: read `~/develop/repo.json` (trailing-comma tolerant). Prints `{action: "list", repos: [...]}`.
- `add --name N [--path P] [--url U] [--branch B] [--ci-yaml Y] [--mergify-yaml M] [--release-yaml R]`: append an entry to `~/develop/repo.json`; an existing entry is returned unchanged. Prints `{action: "add", entry: {...}}`.
- `remove --name N`: drop the entry matching `--name` from `~/develop/repo.json`. Prints `{action: "remove", removed: true}`. Raises `WatchlistError` (exit 1) when the entry is absent.

### `sdc issue --path <repo> <scan|run|validate|cache|ledger>`

Issue-worker pipeline: one `--path <repo>` flag replaces all the old path/flag arguments; every artifact path is auto-derived under `~/develop/<repo>/issue-worker/<run-id>/`. The five user-facing verbs are `scan`, `run` (the full pipeline: scan → classify → verify → issues → ledger + report → validate), `validate` (post-run invariant checks over the last run), `cache` (refresh the discovery + scan cache), and `ledger` (read back the last run's ledger and run the invariant engine). `classify` and `verify` are internal steps folded into `run`. `run` accepts an optional `--dry-run` flag to preview would-be issues without calling `gh`. Each verb dispatches to the `IssueAgent` aggregate and emits JSON (or an exit code) per the sdc contract.

- `--path <repo>`: Path to the AES repo (default: cwd). All other paths are derived from this.
- `scan`: Parse AES spec docs into ScanOutput JSON. Prints rows, fr_groups, rollups, and warnings.
- `run [--dry-run]`: Drive the full pipeline. With `--dry-run`, prints would-be issues without calling `gh`. Without it, opens one GitHub issue per feature folder, writes ledger + report, and validates.
- `validate`: Run the six post-run invariant checks over the last run's ledger + report. Exit 0 when clean, 1 on violations.
- `cache`: Refresh the XDG discovery + scan cache with current content hashes.
- `ledger`: Read the last run's ledger back and run the invariant engine. Prints entries, violations, and count.

### `sdc worktree <create|rm|ls|ensure|git-cwd>`

Native git worktree manager (Orca replacement). `create`, `rm`, `ls`, `ensure`, and `git-cwd` run `git worktree add/remove/list --porcelain` directly and persist a JSON manifest under `~/develop/worktrees/<repo>/worktrees/<name>.json`. `create` takes only `--name`; `repo` defaults to the git repository slug — the `origin` remote repository name when an origin remote is configured (the GitHub repo name), falling back to the git toplevel directory name otherwise — `branch` defaults to name, `parent` defaults to repo, `base_branch` is empty, `force` is False, all derived by the orchestrator. `rm` and `ensure` resolve `repo` the same way when `--repo` is omitted. No Orca binary is required. Output is JSON to stdout with exit codes 0/1/2/3/4.

## Reference

| Artifact | Purpose | Link |
|----------|---------|------|
| PRD | What sdc does and why | [PRD.md](PRD.md) |
| Roadmap | What ships next, in order | [ROADMAP.md](ROADMAP.md) |
| Architecture | Layer contract and linter rules | [ARCHITECTURE.md](ARCHITECTURE.md) |
| Agent guide | How to work safely in this repo | [AGENTS.md](AGENTS.md) |
| Contributing | Branch, commit, and PR conventions | [CONTRIBUTING.md](CONTRIBUTING.md) |
