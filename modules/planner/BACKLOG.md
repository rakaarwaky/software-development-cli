# BACKLOG — Planner Helper

## Progress Overview

The planner helper feature is implemented: PR-plan parsing and DAG validation (cycles, missing dependencies, level computation, linearisation).

## Backlog Status

### FR-PLAN-001: Parse PR Plan

| Aspect       | Detail                                       |
|--------------|----------------------------------------------|
| State        | Done                                         |
| Done         | `capabilities_parse_pr_plan.py` extracts PR entries from the `## PR Plan` section — commit `d084d7a` (2026-12-03) |
| In Progress  | None                                         |
| Risk         | None                                         |
| Updated      | 2026-12-05                                   |

### FR-PLAN-002: Validate DAG

| Aspect       | Detail                                       |
|--------------|----------------------------------------------|
| State        | Done                                         |
| Done         | `capabilities_validate_dag.py` checks duplicate IDs, missing deps, and cycles — commit `d084d7a` (2026-12-03) |
| In Progress  | None                                         |
| Risk         | None                                         |
| Updated      | 2026-12-05                                   |

### FR-PLAN-003: Compute Execution Plan

| Aspect       | Detail                                       |
|--------------|----------------------------------------------|
| State        | Done                                         |
| Done         | `capabilities_compute_execution.py` computes levels, max parallelism, and merge order — commit `d084d7a` (2026-12-03) |
| In Progress  | None                                         |
| Risk         | None                                         |
| Updated      | 2026-12-05                                   |

## Reference

- [ARCHITECTURE.md](../../ARCHITECTURE.md)
- [FRD.md](FRD.md)
- [PRD.md](../../PRD.md)
- [ROADMAP.md](../../ROADMAP.md)
