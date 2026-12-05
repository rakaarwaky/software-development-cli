# BACKLOG — Issue Worker

## Progress Overview

The issue-worker pipeline is ported into an AES feature module: scan,
run, validate, cache, and ledger are exposed as `sdc issue <command>`
subcommands over the `IssueAgent` aggregate. Each takes a single
`--path <repo>` flag; all other artifact paths are auto-derived via
`IssueContext` into per-run `<run-id>/` subdirs under
`~/develop/<repo>/issue-worker/`. Classify and verify are internal
pipeline steps folded into `run` and are not user-facing subcommands.
No-trust is the only classification posture.

## Backlog Status

### FR-ISSUE-001: Scan spec docs

| Aspect | Detail |
|--------|--------|
| State | Done |
| Done | `capabilities_issue_scan.py` parses flat-table and aes-docs entry-table dialects into ScanOutput JSON; discovery path auto-derived from `--path` via `IssueContext` |
| In Progress | None |
| Risk | None |
| Updated | 2026-12-05 |

### FR-ISSUE-002: Classify rows (internal step)

| Aspect | Detail |
|--------|--------|
| State | Done |
| Done | `capabilities_issue_classify.py` applies the deterministic classification table in no-trust posture; folded into `run`, not a user-facing subcommand |
| In Progress | None |
| Risk | None |
| Updated | 2026-12-05 |

### FR-ISSUE-003: Run the pipeline

| Aspect | Detail |
|--------|--------|
| State | Done |
| Done | `capabilities_issue_run.py` drives scan -> classify -> verify -> issues -> ledger + report -> validate with dry-run support; all artifact paths auto-derived from `--path` |
| In Progress | None |
| Risk | None |
| Updated | 2026-12-05 |

### FR-ISSUE-004: Validate the run

| Aspect | Detail |
|--------|--------|
| State | Done |
| Done | `capabilities_issue_validate.py` runs the six invariant checks; ledger and report read back from the most recent `<run-id>/` under the repo's issue-worker base |
| In Progress | None |
| Risk | None |
| Updated | 2026-12-05 |

### FR-ISSUE-005: Verify Done rows (internal step, no-trust)

| Aspect | Detail |
|--------|--------|
| State | Done |
| Done | `capabilities_issue_verify.py` re-checks Done rows against the three proofs; folded into `run` in no-trust posture, not a user-facing subcommand |
| In Progress | None |
| Risk | None |
| Updated | 2026-12-05 |

### FR-ISSUE-006: Cache discovery + scan

| Aspect | Detail |
|--------|--------|
| State | Done |
| Done | `capabilities_issue_cache.py` maintains the XDG sha256-keyed cache; discovery path auto-derived from `--path` |
| In Progress | None |
| Risk | None |
| Updated | 2026-12-05 |

### FR-ISSUE-007: Ledger read-back + invariants

| Aspect | Detail |
|--------|--------|
| State | Done |
| Done | `capabilities_issue_ledger.py` reads the JSONL ledger from the most recent `<run-id>/` and runs the invariant engine |
| In Progress | None |
| Risk | None |
| Updated | 2026-12-05 |

## Reference

- [ARCHITECTURE.md](../../ARCHITECTURE.md)
- [FRD.md](FRD.md)
- [PRD.md](../../PRD.md)
- [ROADMAP.md](../../ROADMAP.md)
