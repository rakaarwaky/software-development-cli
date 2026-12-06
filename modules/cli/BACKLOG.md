# BACKLOG — CLI Surface

## Progress Overview

The `sdc` surface is implemented: stdlib-only argument parsing with host, memory, plan, and helper-doc subcommands, exit codes 0/1/2/3/4, and capability injection from the root entry point.

## Backlog Status

### FR-CLI-001: Subcommand Dispatch

| Aspect       | Detail                                       |
|--------------|----------------------------------------------|
| State        | Done                                         |
| Done         | `cmd_sdc` parses argv and dispatches to host/memory/planner aggregates |
| In Progress  | None                                         |
| Risk         | None                                         |
| Updated      | 2026-11-18                                   |

### FR-CLI-002: Host Subcommand

| Aspect       | Detail                                       |
|--------------|----------------------------------------------|
| State        | Done                                         |
| Done         | `sdc host setup --subdir` and `sdc host cleanup` implemented |
| In Progress  | None                                         |
| Risk         | None                                         |
| Updated      | 2026-11-18                                   |

### FR-CLI-003: Memory Subcommand

| Aspect       | Detail                                       |
|--------------|----------------------------------------------|
| State        | Done                                         |
| Done         | `sdc memory path|read|update|top` implemented |
| In Progress  | None                                         |
| Risk         | None                                         |
| Updated      | 2026-11-18                                   |

### FR-CLI-004: Validate-Plan Subcommand

| Aspect       | Detail                                       |
|--------------|----------------------------------------------|
| State        | Done                                         |
| Done         | `sdc validate-plan <plan-file>` implemented |
| In Progress  | None                                         |
| Risk         | None                                         |
| Updated      | 2026-11-18                                   |

## Reference

| Artifact     | Purpose                                    | Link |
|--------------|--------------------------------------------|------|
| DESIGN       | Surface layer design contract              | [DESIGN.md](DESIGN.md) |
| ARCHITECTURE | System boundaries, tech stack, and infra   | [ARCHITECTURE.md](../../ARCHITECTURE.md) |
| FRD          | Functional requirements specification      | [FRD.md](FRD.md) |
| PRD          | Business goals, user stories, and scope    | [PRD.md](../../PRD.md) |
| Roadmap      | Timeline, phasing, and dependencies        | [ROADMAP.md](../../ROADMAP.md) |