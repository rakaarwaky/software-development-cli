# README — software-development-cli (`sdc`)

## Project Overview

`sdc` is a single stdlib-only Python CLI that consolidates the helper scripts
used by the `software-development` skills (`implement`, `planner`, `execute-plan`)
into one binary. It provides `sdc <subcommand>` dispatch to the host, memory,
planner, watchlist, issue, worktree, and orch capabilities, so skill step files stay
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
| 3 | Host setup | `sdc host setup --subdir <implement|plan|planner|execute|execute-plan|grill|deep-review|deep-clean|dogfood|debug|issue-worker|issue|pr-babysit>` |
| 4 | Memory path | `sdc memory path` |
| 5 | Memory update | `echo '{"patterns":[...]}' \| sdc memory update [--file <path>]` |
| 6 | Memory top | `sdc memory top [--n N] [--category NAME]` |
| 7 | Validate plan | `sdc validate-plan <plan-doc-path>` |
| 8 | Watchlist | `sdc watchlist <list\|add\|remove>` — `list`: `--repo` optional filter; `add`: `--name` required, others optional (merge); `remove`: `--name` required |
| 9 | Issue worker | `sdc issue scan --path <repo>` / `sdc issue open --path <issue.json>` |
| 10 | Worktree manager | `sdc worktree <create|rm|ls> [flags]` |
| 11 | Orchestration lane | `sdc orch <verb>` (see `sdc orch` section) |

### `sdc host <setup|cleanup>`

- `setup --subdir <implement|plan|planner|execute|execute-plan|grill|deep-review|deep-clean|dogfood|debug|issue-worker|issue|pr-babysit>`: Resolves the git repo slug and creates `~/develop/<repo-slug>/<subdir>/<run_id>/`, then prints JSON `{python, scratch_dir, run_id}`.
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

- `list [--repo R]`: read `~/develop/repo.json` (trailing-comma tolerant). Without `--repo`, lists all entries; with `--repo R`, returns only the entry matching that repo name. Prints `{action: "list", repos: [...]}`.
- `add --name N [--path P] [--url U] [--branch B] [--ci-yaml Y] [--mergify-yaml M] [--release-yaml R]`: create or update a repo entry. `--name` is required; all other flags are optional. When the entry already exists, only the provided fields are merged into it — unspecified fields are preserved. Prints `{action: "add", entry: {...}}`.
- `remove --name N`: drop the entry matching `--name` from `~/develop/repo.json`. The `--name` flag is required. Prints `{action: "remove", removed: true}` when the entry was present, `{action: "remove", removed: false}` when it was absent (idempotent no-op, exit 0).

### `sdc issue scan|open`

Issue-worker pipeline: two user-facing verbs — `scan` and `open`. `scan --path <repo>` parses AES spec docs into PR-grouped JSON (rows, fr_groups, rollups, warnings); `open --path <issue.json>` reads an LLM-written issue.json file and opens one GitHub issue per feature folder. Each verb dispatches to the `IssueAgent` aggregate and emits JSON (or an exit code) per the sdc contract.

- `scan --path <repo>`: Parse AES spec docs into PR-grouped JSON. Prints rows, fr_groups, rollups, and warnings.
- `open --path <issue.json>`: Open GitHub issues from an LLM-written issue.json file.

### `sdc worktree <create|rm|ls>`

Native git worktree manager (Orca replacement). `create`, `rm`, and `ls` run `git worktree add/remove/list --porcelain` directly and persist a JSON manifest under `~/develop/<repo>/worktrees/<name>.json`. `create` is idempotent: if the manifest for `(repo, name)` already exists it returns the existing manifest without touching git. `create --name <name>` takes only the worktree name; the repo slug is derived from the current git toplevel. `rm --name <name>` removes the worktree and its manifest; the manifest is unlinked before the git worktree is removed so a crash never leaves a stale manifest, and a missing manifest is a usage error (exit 2). `ls --repo <slug>` lists manifests for the given repo slug; the flag is required. No Orca binary is required. Output is JSON to stdout with exit codes 0/1/2/3/4.

### `sdc orch <command>`

Orch lane (Orca replacement). Eighteen verbs under `sdc orch <verb>`:

- `run-create`: Create a fresh Run dir with its manifest; print its path.
- `run-use`: Resume coordinating the repo's current Run; print its path.
- `worker-start`: Launch a headless CLI worker in the background; record its PID.
- `worker-show`: Inspect one worker (alive?, state?, last signal files?).
- `worker-read`: Return the last N lines of one worker's log.
- `worker-stop`: Fence + SIGTERM one stuck worker; drop its PID file.
- `worker-wait`: Block (bounded) until one worker settles or the timeout elapses.
- `worker-teardown`: Settle every live worker in the Run (idempotent SIGTERM + PID drop).
- `send`: Append a message to a recipient's inbox file (two-way mailbox).
- `reply`: Append a reply to the original sender's inbox file.
- `inbox`: List one agent's inbox messages (JSONL) as JSON.
- `gate-create`: Create an open decision gate with a subject.
- `gate-resolve`: Resolve an open gate (approved or denied + note).
- `gate-list`: List every gate (resolved and open) as JSON.
- `task-create`: Write the task DAG JSON into the Run dir.
- `task-list`: Return the task DAG with per-task status.
- `task-dispatch-ready`: List tasks whose dependencies are all settled-and-succeeded.
- `task-settle`: Record one task's outcome (from a worker's `.done.json` or explicit `--outcome`).

Run-dir scope is usually set with `--repo` or `--run-dir`; `task-create` takes `--tasks`, and `task-settle` takes `--task`.

## Reference

| Artifact | Purpose | Link |
|----------|---------|------|
| PRD | What sdc does and why | [PRD.md](PRD.md) |
| Roadmap | What ships next, in order | [ROADMAP.md](ROADMAP.md) |
| Architecture | Layer contract and linter rules | [ARCHITECTURE.md](ARCHITECTURE.md) |
| Agent guide | How to work safely in this repo | [AGENTS.md](AGENTS.md) |
| Contributing | Branch, commit, and PR conventions | [CONTRIBUTING.md](CONTRIBUTING.md) |
