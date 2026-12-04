# ROADMAP — software-development-cli

## Progress Overview

All seven tracked features of `sdc` — CLI surface, git helper, host helper, memory helper, planner helper, issue worker, and worktree manager — are implemented on the AES 7-layer architecture, shipped through the XDG installer, and passing the documented quality gates. The roadmap below tracks their priority and state; backlog evidence (commit hashes) lives in each feature's `BACKLOG.md`. Condition as of 2026-12-05: no P0/P1/P2 item is `Ready`, `In Progress`, or `In Review`; the only open gate finding is a pre-existing `ruff::I001` import-ordering nit in the worktree orchestrator.

## Roadmap Status

### PR-SDC-001: CLI Surface

| Aspect       | Detail                                    |
|--------------|-------------------------------------------|
| Priority     | P0                                        |
| State        | Done                                      |
| Backlog      | [BACKLOG.md](modules/cli/BACKLOG.md)      |

### PR-SDC-002: Git Helper

| Aspect       | Detail                                    |
|--------------|-------------------------------------------|
| Priority     | P1                                        |
| State        | Done                                      |
| Backlog      | [BACKLOG.md](modules/git/BACKLOG.md)      |

### PR-SDC-003: Host Helper

| Aspect       | Detail                                    |
|--------------|-------------------------------------------|
| Priority     | P1                                        |
| State        | Done                                      |
| Backlog      | [BACKLOG.md](modules/host/BACKLOG.md)     |

### PR-SDC-004: Issue Worker

| Aspect       | Detail                                    |
|--------------|-------------------------------------------|
| Priority     | P1                                        |
| State        | Done                                      |
| Backlog      | [BACKLOG.md](modules/issue/BACKLOG.md)    |

### PR-SDC-005: Memory Helper

| Aspect       | Detail                                    |
|--------------|-------------------------------------------|
| Priority     | P1                                        |
| State        | Done                                      |
| Backlog      | [BACKLOG.md](modules/memory/BACKLOG.md)   |

### PR-SDC-006: Planner Helper

| Aspect       | Detail                                    |
|--------------|-------------------------------------------|
| Priority     | P1                                        |
| State        | Done                                      |
| Backlog      | [BACKLOG.md](modules/planner/BACKLOG.md)  |

### PR-SDC-007: Worktree Manager

| Aspect       | Detail                                    |
|--------------|-------------------------------------------|
| Priority     | P1                                        |
| State        | Done                                      |
| Backlog      | [BACKLOG.md](modules/worktree/BACKLOG.md) |

## Reference

| Artifact     | Purpose                                    | Link                       |
|--------------|--------------------------------------------|----------------------------|
| PRD          | Business goals, user stories, and scope    | [PRD.md](PRD.md)           |
| Architecture | System boundaries, tech stack, and infra   | [ARCHITECTURE.md](ARCHITECTURE.md) |