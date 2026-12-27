# PRD — software-development-cli

## Project Overview

    [Skills] --> [sdc CLI] --> [Host / Memory / Planner / Watchlist / Issue / Worktree capabilities]

**software-development-cli (`sdc`)** is a project that consolidates the helper
scripts used by the `software-development` skills (`implement`, `planner`,
`execute-plan`) into one stdlib-only Python CLI. It serves skill authors and
maintainers who need one uniform command surface instead of per-skill
`python3 .../scripts/*.py` calls. The project matters because every new skill
currently repeats its own helper-script plumbing, and skill step files grow
noisy with absolute script paths; without `sdc`, maintenance cost scales with
each added skill.

## Goals

- One `sdc` command with the `host`, `memory`, `validate-plan`, `watchlist`, `issue`, and `worktree` subcommands replaces every per-skill helper script.
- Skill step files invoke `sdc ...` instead of `python3 .../scripts/*.py`, keeping them thin and consistent.
- The codebase passes the AES 7-layer architecture scan with zero CRITICAL and zero HIGH violations.
- The tool runs on Python 3.9+ stdlib alone, with no third-party runtime dependencies.

## Non-Goals

- No MCP server; skills call `sdc` directly.
- No Windows support; the tool targets Linux hosts, matching the original `host.py` constraint.
- No web UI or API server.
- `releasing` — uses `orca`/`gh`/git-cliff directly with no `sdc` coupling; out of scope for this project.

## Target Users

| Persona | Need | Current Pain | Desired Outcome |
|---------|------|--------------|-----------------|
| Skill author | A uniform CLI for host setup, memory, and plan validation across skills | Repeats helper-script plumbing per skill | Writes skill step files that call `sdc` subcommands |
| Skill maintainer | One place to change host/memory/plan behavior | Patches several `scripts/*.py` copies per repo | Changes `modules/` once and re-installs `sdc` |
| CI maintainer | Reproducible gates for the tool | No single lint/test/type-check entry point | Runs the documented `pytest` + `mypy` + `lint-arwaky-cli` gates |

## Scope

### In Scope

- `sdc host setup|cleanup` for per-repo artifact directories, implemented on the AES 7-layer architecture and shipped through the XDG installer.
- `sdc memory path|read|update|top` for per-repo memory files, implemented on the AES 7-layer architecture and shipped through the XDG installer.
- `sdc validate-plan` for PR-plan DAG validation, implemented on the AES 7-layer architecture and shipped through the XDG installer.
- `sdc watchlist <list|add|remove>` for the repo watchlist (read/write `~/develop/repo.json`), implemented on the AES 7-layer architecture and shipped through the XDG installer.
- `sdc issue <scan|open>` for the issue-worker pipeline, implemented on the AES 7-layer architecture and shipped through the XDG installer.
- `sdc worktree <create|rm|ls>` for native git worktree management, implemented on the AES 7-layer architecture and shipped through the XDG installer.
- `sdc orch <verb>` for the file-based orchestration lane (worker lifecycle, mailbox, gates, task DAG), implemented on the AES 7-layer architecture and shipped through the XDG installer.
- `sdc` CLI surface dispatching to host, memory, planner, watchlist, issue, worktree, and orch contracts, shipped through `scripts/install.sh` to `~/.local/bin/sdc`.

### Out of Scope

- Windows support.
- MCP server or API server surfaces.
- Web UI.

---

## Project Requirements

### PR-SDC-001: CLI Surface

#### User Stories

| As a | I want | So that | Priority |
|------|--------|---------|----------|
| Skill author | to call `sdc <host|memory|validate-plan|issue|worktree|watchlist|orch>` with flags, installed via `scripts/install.sh` and built on the AES 7-layer architecture | skill step files stay thin | P0 |

#### Proposed Solution

A single `sdc` entry point parses argv, dispatches each subcommand to its
contract aggregate, and renders JSON output to stdout with exit codes 0/1/2/3/4.
The `modules/` tree follows the AES 7-layer architecture wired from a root
entry, CI runs `lint-arwaky-cli scan modules`, `pytest`, and `mypy`, and
`scripts/install.sh` installs `sdc` to `~/.local/bin/sdc`.

#### Main User Flow

1. Author writes `sdc host setup --subdir implement` in a skill step file.
2. `sdc` parses the subcommand and dispatches to the host aggregate.
3. `sdc` prints the JSON result and exits with the aggregate's code.

### PR-SDC-002: Watchlist Helper

#### User Stories

| As a | I want | So that | Priority |
|------|--------|---------|----------|
| Skill author | to call `sdc watchlist <list|add|remove>` | I can read/write the repo watchlist | P1 |

#### Proposed Solution

`sdc watchlist <list|add|remove>` reads/writes `~/develop/repo.json`
(trailing-comma tolerant). `list [--repo R]` prints `{action: "list", repos: [...]}`;
without `--repo` all entries are listed, with it only the matching entry.
`add` appends or returns an existing entry and prints `{action: "add", entry: {...}}`;
`remove` drops the entry and prints `{action: "remove", removed: true}`.
Classified failures emit a JSON error object to stderr with exit codes 0/1/2.

#### Main User Flow

1. Author runs `sdc watchlist list` to see all tracked repos.
2. Author runs `sdc watchlist list --repo my-repo` to see one tracked repo.
3. Author runs `sdc watchlist add --name my-repo --path /tmp/my-repo` to add a repo.
4. Author runs `sdc watchlist remove --name my-repo` to drop a repo.

### PR-SDC-003: Host Helper

#### User Stories

| As a | I want | So that | Priority |
|------|--------|---------|----------|
| Skill author | to create per-repo artifact directories with a subdir parameter | each skill gets an isolated scratch area | P1 |

#### Proposed Solution

`sdc host setup --subdir <implement|plan|planner|execute|execute-plan|grill|deep-review|deep-clean|dogfood|debug|issue-worker|issue|pr-babysit>` creates
`~/develop/<repo-slug>/<subdir>/{run_id}/` and prints JSON
`{python, scratch_dir, run_id}`. `sdc host cleanup <paths...>` unlinks each
given path and skips missing ones.

#### Main User Flow

1. Skill step calls `sdc host setup --subdir implement` at session start.
2. `sdc` resolves the repo slug and Python interpreter, creates the directory, and prints JSON.
3. Skill step calls `sdc host cleanup <paths...>` at session end.

### PR-SDC-004: Issue Worker

#### User Stories

| As a | I want | So that | Priority |
|------|--------|---------|----------|
| Skill author | to run the issue-worker pipeline (`sdc issue scan` then `sdc issue open`) | spec docs become GitHub issues | P1 |

#### Proposed Solution

`sdc issue <scan|open>` drives spec-doc scanning and GitHub issue opening over AES spec docs. `scan` parses spec docs into PR-grouped JSON; `open` reads an LLM-written issue.json file and opens one GitHub issue per feature folder. Each subcommand dispatches to a protocol capability on the `IssueAgent` aggregate and emits JSON (or an exit code) per the sdc contract.

#### Main User Flow

1. Author runs `sdc issue scan --path <repo>` to parse spec docs into PR-grouped JSON.
2. Author writes an `issue.json` file from the scan output.
3. Author runs `sdc issue open --path <issue.json>` to open GitHub issues.

### PR-SDC-005: Memory Helper

#### User Stories

| As a | I want | So that | Priority |
|------|--------|---------|----------|
| Skill author | to read and merge structured memory per repo | agents keep persistent notes across sessions | P1 |

#### Proposed Solution

`sdc memory path|read|update|top` manages a per-repo memory file under
`~/develop/<reponame>/memory/`. `update` merges a JSON spec from stdin
(or `--file`) into the file under an exclusive lock, skipping lines that
already exist.

#### Main User Flow

1. Skill step calls `sdc memory path` to learn where memory lives.
2. Skill step calls `sdc memory read` or `sdc memory top` to load it.
3. Skill step pipes a JSON spec into `sdc memory update` to merge new notes.
4. Skill step calls `sdc memory top` to pull the most-recurring patterns without parsing the whole file.

### PR-SDC-006: Planner Helper

#### User Stories

| As a | I want | So that | Priority |
|------|--------|---------|----------|
| Skill author | to validate a PR-plan DAG before execution | execution runs only acyclic, dependency-complete plans | P1 |

#### Proposed Solution

`sdc validate-plan <plan-doc-path>` parses the `## PR Plan` section of a
plan document, validates the dependency DAG (unique IDs, valid references,
no cycles), computes level assignments, and reports max parallelism as JSON.

#### Main User Flow

1. Author saves a plan document with a `## PR Plan` section.
2. Author runs `sdc validate-plan <plan-doc-path>`.
3. `sdc` prints a JSON report with `valid`, `pr_count`, `levels`, `max_parallelism`, and any errors.

### PR-SDC-007: Worktree Manager

#### User Stories

| As a | I want | So that | Priority |
|------|--------|---------|----------|
| Skill author | to call `sdc worktree create|rm|ls` | Orca's worktree catalog is replaced by a native stdlib `git worktree` capability with a JSON manifest | P1 |

#### Proposed Solution

`sdc worktree <verb>` runs `git worktree add/remove/list --porcelain` directly and persists a per-worktree JSON manifest under `~/develop/<repo>/worktrees/<name>.json` carrying `name`, `repo`, `path`, `branch`, `parent`, `status`, and `created_at`. No Orca binary is required. Output is JSON to stdout with exit codes 0/1/2/3/4; classified failures emit `{"error", "class"}` to stderr.

#### Main User Flow

1. Author runs `sdc worktree create --name <name>` to create a worktree and its manifest.
2. Author runs `sdc worktree ls --repo <slug>` to list manifests for a repo.
3. Author runs `sdc worktree rm --name <name>` to remove a worktree and its manifest.

### PR-orch-008: orch

#### User Stories

| As a | I want | So that | Priority |
|------|--------|---------|----------|
| Coordinator agent | to spawn a headless CLI worker that writes its outcome to a signal file | I can run supervised worker processes without the Orca runtime | P1 |
| Coordinator agent | to wait for a worker to settle and read its result | I can block on completion without polling | P1 |
| Coordinator agent | to exchange two-way messages with workers via the Run-dir inbox | I can hand follow-ups back to workers that already reported | P1 |

#### Proposed Solution

`sdc orch <verb>` drives a file-based Orchestration Run dir under `~/develop/<repo>/orch/current`: `run-create` and `run-use` for run lifecycle, `worker-start`, `worker-show`, `worker-read`, `worker-stop`, `worker-wait`, and `worker-teardown` for headless CLI workers (PID files, `<worker>.log`, `.done.json`/`.blocked.json` signals), `send`, `reply`, and `inbox` for the two-way JSONL mailbox, `gate-create`, `gate-resolve`, and `gate-list` for decision gates, and `task-create`, `task-list`, `task-dispatch-ready`, and `task-settle` for the dependency task DAG. Stdlib-only, no Orca runtime dependency. Output is JSON to stdout with exit codes 0/1/2/3/4; classified failures emit `{"error", "class"}` to stderr.

#### Main User Flow

1. Author runs `sdc orch run-create --objective "<goal>"` to establish the Run dir and manifest.
2. Author runs `sdc orch worker-start --cli "<command>" --worker w1 --spec "<spec>"` to spawn a headless worker.
3. Author runs `sdc orch worker-wait --worker w1` and reads the settled result.
4. Author runs `sdc orch gate-resolve --gate 1 --resolution approved` to settle the task DAG.

## Reference

| Artifact | Purpose | Link |
|----------|---------|------|
| PRD | Business goals, user stories, and scope | [PRD.md](PRD.md) |
| Backlog | What is true now, with evidence | [modules/cli/BACKLOG.md](modules/cli/BACKLOG.md) |
| Roadmap | Timeline, phasing, and dependencies | [ROADMAP.md](ROADMAP.md) |
| Architecture | System boundaries, tech stack, and infra | [ARCHITECTURE.md](ARCHITECTURE.md) |
