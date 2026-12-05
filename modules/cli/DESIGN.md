# Design — cli

## Design Overview

The cli module is a surface-only feature (AES702 single-subsystem). It
exposes argparse subcommands that parse arguments, delegate to the
dispatcher or capability agents, and format results. The surface never
implements business logic; it imports only from `shared/` and sibling
feature modules via their public capability agents.

## Design Requirements

### DS-CLI-001: Subcommand dispatch

| Subcommand | Delegates to | Exit code contract |
|------------|-------------|-------------------|
| scan | IScanAgent | 0 clean, 1 findings, 2 usage |
| fix | IFixAgent | 0 applied, 1 skipped, 2 usage |
| report | IReportAgent | 0 success, 2 usage |
| doctor | IDoctorAgent | 0 healthy, 1 degraded, 2 usage |

### DS-CLI-002: No capability import on the surface

Every surface handler talks only to the injected capability agents.
The composition root wires concrete capabilities at construction time;
the surface never imports a capability module directly.

### DS-CLI-003: Exit-code contract

Every command exits with the code the workspace exit-code contract
assigns to its outcome (see `modules/shared/FRD.md`).

## Reference

| Artifact | Purpose | Link |
|----------|---------|------|
| PRD | Business goals, user stories, and scope | [PRD.md](../../PRD.md) |
| Backlog | Task tracking and implementation status | [BACKLOG.md](BACKLOG.md) |
| Roadmap | Timeline, phasing, and dependencies | [ROADMAP.md](../../ROADMAP.md) |
| Architecture | System boundaries, tech stack, and infra | [ARCHITECTURE.md](../../ARCHITECTURE.md) |
