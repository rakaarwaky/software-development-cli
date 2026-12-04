# BACKLOG — Issue Worker

## Progress Overview

The issue-worker pipeline is ported into an AES feature module: scan,
classify, run, validate, verify, cache, and ledger are exposed as
`sdc issue <command>` subcommands over the `IssueAgent` aggregate.

## Backlog Status

### FR-ISSUE-001: Scan spec docs

| Aspect       | Detail                                       |
|--------------|----------------------------------------------|
| State        | Done                                         |
| Done         | `capabilities_issue_scan.py` parses flat-table and aes-docs entry-table dialects into ScanOutput JSON |
| In Progress  | None                                         |
| Risk         | None                                         |
| Updated      | 2026-11-30                                   |

### FR-ISSUE-002: Classify rows

| Aspect       | Detail                                       |
|--------------|----------------------------------------------|
| State        | Done                                         |
| Done         | `capabilities_issue_classify.py` applies the deterministic classification table; templates fold in as internal scaffolding |
| In Progress  | None                                         |
| Risk         | None                                         |
| Updated      | 2026-11-30                                   |

### FR-ISSUE-003: Run the pipeline

| Aspect       | Detail                                       |
|--------------|----------------------------------------------|
| State        | Done                                         |
| Done         | `capabilities_issue_run.py` drives scan -> classify -> verify -> issues -> ledger + report -> validate with dry-run support |
| In Progress  | None                                         |
| Risk         | None                                         |
| Updated      | 2026-11-30                                   |

### FR-ISSUE-004: Validate the run

| Aspect       | Detail                                       |
|--------------|----------------------------------------------|
| State        | Done                                         |
| Done         | `capabilities_issue_validate.py` runs the six invariant checks with opt-in `--gh` liveness |
| In Progress  | None                                         |
| Risk         | None                                         |
| Updated      | 2026-11-30                                   |

### FR-ISSUE-005: Verify Done rows (zero trust)

| Aspect       | Detail                                       |
|--------------|----------------------------------------------|
| State        | Done                                         |
| Done         | `capabilities_issue_verify.py` re-checks Done rows against the three proofs |
| In Progress  | None                                         |
| Risk         | None                                         |
| Updated      | 2026-11-30                                   |

### FR-ISSUE-006: Cache discovery + scan

| Aspect       | Detail                                       |
|--------------|----------------------------------------------|
| State        | Done                                         |
| Done         | `capabilities_issue_cache.py` maintains the XDG sha256-keyed cache |
| In Progress  | None                                         |
| Risk         | None                                         |
| Updated      | 2026-11-30                                   |

### FR-ISSUE-007: Ledger read-back + invariants

| Aspect       | Detail                                       |
|--------------|----------------------------------------------|
| State        | Done                                         |
| Done         | `capabilities_issue_ledger.py` reads the JSONL ledger and runs the invariant engine |
| In Progress  | None                                         |
| Risk         | None                                         |
| Updated      | 2026-11-30                                   |

## Reference

- [ARCHITECTURE.md](../../ARCHITECTURE.md)
- [FRD.md](FRD.md)
- [PRD.md](../../PRD.md)
- [ROADMAP.md](../../ROADMAP.md)
