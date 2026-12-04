---
trigger: always
description: "AGENTS.md operational guide for software-development-cli (sdc)."
---

# AGENTS — software-development-cli

## Agent Overview

`sdc` is the single binary that consolidates the helper scripts used by the
`software-development` skills (`implement`, `planner`, `execute-plan`) into one
stdlib-only Python CLI. It provides `sdc <subcommand>` dispatch to the host,
memory, planner, git, issue, and worktree capabilities so skill step files stay thin. Agents generating
code, docs, or suggestions must only edit files under `modules/` and must
keep every flag and subcommand term in lockstep across `README.md`,
`AGENTS.md`, and the FRD.md files in each feature folder.

## Runtime

| Aspect          | Detail                                          |
|-----------------|-------------------------------------------------|
| Language        | Python 3.9+                                     |
| Environment     | `uv` (Python package manager)                   |
| Artifacts       | `modules/` AES layers, `scripts/install.sh`     |
| Package Manager | uv                                              |
| Version Probe   | `uv --version`                                  |
| Setup           | `bash scripts/install.sh --check`               |
| Activation      | `source .venv/bin/activate`                     |

## Project Structure

```text
.
├── PRD.md                      # What sdc does and why
├── ROADMAP.md                  # What ships next, in order
├── README.md                   # How to use/run
├── AGENTS.md                   # This file — how to work here safely
├── CONTRIBUTING.md             # Branch, commit, and PR conventions
├── ARCHITECTURE.md             # Layer contract and linter rule catalog
├── scripts/
│   └── install.sh              # XDG bin installer
└── modules/                    # AES layer implementation
    ├── cli/                    # Surface layer (CLI dispatch)
    │   ├── src/                # surface_sdc_command
    │   ├── FRD.md              # Feature requirements
    │   └── BACKLOG.md          # Feature backlog
    ├── planner/                # PR Plan validator feature
    │   ├── src/                # capabilities_plan_validator
    │   ├── FRD.md
    │   └── BACKLOG.md
    ├── memory/                 # Memory store feature
    │   ├── src/                # capabilities_memory_store
    │   ├── FRD.md
    │   └── BACKLOG.md
    ├── host/                   # Host helper feature
    │   ├── src/                # capabilities_host_helper
    │   ├── FRD.md
    │   └── BACKLOG.md
    ├── git/                    # Repo/GitHub awareness (sibling of worktree)
    │   ├── src/                # capabilities_git_watchlist + capabilities_git_gh
    │   ├── FRD.md
    │   └── BACKLOG.md
    ├── issue/                  # Issue worker pipeline
    │   ├── src/                # capabilities_issue_*
    │   ├── FRD.md
    │   └── BACKLOG.md
    ├── shared/                 # Shared kernel (flat src/)
    │   ├── src/                # taxonomy_sdc_constant / _error / _vo + utility_sdc_common
    │   ├── DATA.md
    │   └── BACKLOG.md
    ├── worktree/               # Native git worktree manager
    │   ├── src/                # agent + capabilities_worktree_*
    │   ├── FRD.md
    │   └── BACKLOG.md
    └── root_sdc_entry.py       # Root entry (wires capabilities → surface)
```

## Commands

| Category    | Command                              | Scope      | CI Gate              |
|-------------|--------------------------------------|------------|----------------------|
| Test (all)  | `python3 -m pytest modules/ -q`      | All        | ci.yml: Module tests |
| Test (unit) | `python3 -m pytest modules/ -q -m "not dogfood"` | One unit | ci.yml: Skills and shared tests |
| Test (file) | `python3 -m pytest <path-to-test-file> -q` | One file | ci.yml: Module tests |
| Lint        | `lint-arwaky-cli scan modules`       | All        | ci.yml: Architecture scan |
| Type Check  | `python3 -m mypy modules/`           | All        | ci.yml: Python compile check |
| Arch Scan   | `lint-arwaky-cli scan modules`       | All        | ci.yml: Architecture scan |

## Reference

| Artifact     | Purpose                                    | Link |
|--------------|--------------------------------------------|------|
| README       | What the tool does, every command, install | [README.md](README.md) |
| CONTRIBUTING | Branch, commit, and PR conventions         | [CONTRIBUTING.md](CONTRIBUTING.md) |
| ARCHITECTURE | Layer contract for every crate             | [ARCHITECTURE.md](ARCHITECTURE.md) |
| ROADMAP      | What ships next, in order                  | [ROADMAP.md](ROADMAP.md) |
| PRD          | What the product does and why              | [PRD.md](PRD.md) |

The main clone (default-branch checkout) is read-only by convention; agents do all
branch/checkout work through `sdc worktree create --repo software-development-cli
--name <task-slug>` and target the returned path. `modules/` is the only editable
region; every subcommand and flag above is wired by `modules/root_sdc_entry.py`.
`shared/src/` is flat (taxonomy + `utility_sdc_common.py` at its root, no
per-domain subfolders). At HEAD the only open quality-gate finding is a `ruff::I001`
import-ordering violation in `modules/worktree/src/agent_worktree_orchestrator.py`
(last observed 2026-12-05).