# README — software-development-cli (`sdc`)

## Project Overview

`sdc` is a single stdlib-only Python CLI that consolidates the helper scripts
used by the `software-development` skills (`implement`, `planner`, `execute-plan`)
into one binary. It provides `sdc <subcommand>` dispatch to the host, memory,
planner, pool, git, issue, and worktree capabilities, so skill step files stay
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
| 8 | Pool grok | `sdc pool grok <session-id> [--wait]` |
| 9 | Git watchlist | `sdc git watchlist <list|get|add|remove> [--owner O] [--name N] [--path P] [--base-branch B]` |
| 10 | Git checks | `sdc git checks --pr <n> [--repo owner/repo]` |
| 11 | Git gate | `sdc git gate --pr <n> [--draft] [--author login]` |
| 12 | Issue worker | `sdc issue <scan|classify|run|validate|verify|cache|ledger> [flags]` |
| 13 | Worktree manager | `sdc worktree <create|rm|ls|ensure|git-cwd> [flags]` |

### `sdc host <setup|cleanup|scratch>`

- `setup --subdir <implement|plan|execute|debug|deep-review|deep-clean|dogfood|issue-worker|issue|pr-babysit|grill>`: Resolves the git repo slug and creates `~/develop/<repo-slug>/<subdir>/<run_id>/`, then prints JSON `{python, scratch_dir, run_id}`.
- `cleanup <paths...>`: Unlinks/removes each path under `~/develop`; missing paths are skipped.
- `scratch --subdir <subdir> [--run-id <id>]`: Resolves the scratch path for a given subdir/run_id; prints JSON `{path, run_id}`.

### `sdc memory <path|read|update|top>`

- `path`: Print the memory file path for this workspace.
- `read`: Print the memory file contents (empty if missing).
- `update [--file <path>]`: Merge a JSON spec from stdin (or `--file`) into the memory file under an exclusive lock. The spec accepts `patterns` and an optional `run` object; `run.workflow` records the originating skill (`impl`/`exec`/`plan`/`grill`) as a `- **Workflow**:` body line.
- `top [--n N] [--category NAME]`: Print the top N common issue patterns as JSON (`patterns` sorted count-desc, `total`, `exists`), optionally filtered by category (case-insensitive). Read-only.

### `sdc validate-plan <plan-doc-path>`

Validates the `## PR Plan` section of a plan document: parses PR entries, validates the dependency DAG (unique IDs, valid references, no cycles), computes level assignments, and reports max parallelism as JSON.

### `sdc pool grok <session-id> [--wait]`

Polls a Grok Build session running in an Orca terminal and detects completion. Reads the rendered terminal screen with `orca terminal read --screen --json` (a full-screen TUI renders to the screen, not the PTY stream) and paces with `orca terminal wait --for tui-idle`.

- `<session-id>`: the Orca terminal handle of the running Grok session.
- `--wait`: block until completion, failure, or deadline (default: single non-blocking probe).
- `--deadline-hours` (default 2): wait-mode polling deadline.
- `--wait-ms` (default 15000): per-cycle `tui-idle` wait timeout.
- `--idle-confirm` (default 2): consecutive idle+final-report cycles before declaring done.
- `--sentinel` (default `EXECUTE_PLAN_COMPLETE`): completion sentinel to look for on screen.
- `--tail` (default 50): number of trailing screen lines to include in the result.
- `--orca`: override the Orca CLI executable.

Prints JSON `{session, status, sentinel, final_report, terminal_status, timed_out, cycles, cli_errors, tail}` to stdout. `status` is `done`/`running`/`failed`/`unknown`. Exit codes: `0` = done or running, `1` = failed/unknown/unwired, `3` = wait deadline exceeded. The orca CLI resolves via `--orca` → `ORCA_CLI_COMMAND` → `ORCA` → `orca-ide`/`orca` on `PATH`.

### `sdc git <watchlist|checks|gate>`

Repo/GitHub awareness, sibling of the host helper.

- `watchlist <list|get|add|remove> [--owner O] [--name N] [--path P] [--base-branch B]`: read/write `~/develop/repo.json` (trailing-comma tolerant). `list` prints `{action, repos}`; `get`/`add` print `{action, entry}`; `remove` prints `{action, removed}`.
  - `--owner O`: repo owner (used with `--name` to identify `owner/name`; required for get/add/remove).
  - `--name N`: repo name (used with `--owner` to identify `owner/name`; required for get/add/remove).
  - `--path P`: repo local path (only read on `add`).
  - `--base-branch B`: repo base branch (only read on `add`).
- `checks --pr <n> [--repo owner/repo]`: wrap `gh pr checks` into a green/red/pending verdict. Prints compact JSON `{state, green, rollup, per_check}`. Exit codes: `0` = green, `1` = red or pending.
- `gate --pr <n> [--repo owner/repo] [--draft] [--author login]`: author/merge gate. Prints `OK: author=<login>` (exit 0) or `REFUSED: <reason>` (exit 1). Default expected author is `rakaarwaky`.

### `sdc issue <scan|classify|run|validate|verify|cache|ledger>`

Issue-worker pipeline: scan spec docs → classify → run → validate → verify → cache → ledger. Each verb dispatches to the `IssueAgent` aggregate and emits JSON (or an exit code) per the sdc contract.

### `sdc worktree <create|rm|ls|ensure|git-cwd>`

Native git worktree manager (Orca replacement). `create`, `rm`, `ls`, `ensure`, and `git-cwd` run `git worktree add/remove/list --porcelain` directly and persist a JSON manifest under `~/develop/worktrees/<repo>/worktrees/<name>.json`. No Orca binary is required. Output is JSON to stdout with exit codes 0/1/2/3/4.

## Reference

| Artifact | Purpose | Link |
|----------|---------|------|
| PRD | What sdc does and why | [PRD.md](PRD.md) |
| Roadmap | What ships next, in order | [ROADMAP.md](ROADMAP.md) |
| Architecture | Layer contract and linter rules | [ARCHITECTURE.md](ARCHITECTURE.md) |
| Agent guide | How to work safely in this repo | [AGENTS.md](AGENTS.md) |
| Contributing | Branch, commit, and PR conventions | [CONTRIBUTING.md](CONTRIBUTING.md) |
