# FRD — Issue Worker

## Feature Overview

```text
[Surface] --> [IssueAgent] --> [IssueScan / IssueRun / IssueValidate / IssueCache / IssueLedger]
[IssueAgent] --> [IIssueAggregate] (contract)
[IssueScan] --> [IIssueScanProtocol] (contract)
[IssueRun] --> [IIssueRunProtocol] (contract)
[IssueValidate] --> [IIssueValidateProtocol] (contract)
[IssueCache] --> [IIssueCacheProtocol] (contract)
[IssueLedger] --> [IIssueLedgerProtocol] (contract)
[Internal: IssueClassify] --> [IIssueClassifyProtocol] (contract)
[Internal: IssueVerify] --> [IIssueVerifyProtocol] (contract)
[Surface] --> [utility_issue_helper] (shared stateless logic)
```

The **Issue Worker** feature ports the `issue-worker` skill pipeline into
an AES feature module. It reads AES spec docs, classifies every row
deterministically in no-trust posture, opens one GitHub issue per feature
folder for the actionable rows, writes a JSONL ledger, and runs
post-run invariant checks. Direction is repo -> issues only.

The user-facing surface is 5 subcommands: `scan`, `run`, `validate`,
`cache`, `ledger`. Each takes a single `--path <repo>` flag; every other
artifact path is auto-derived from that root via `IssueContext`.
Classify and verify are internal pipeline steps folded into `run` and are
not exposed as subcommands.

## Functional Requirements

### FR-ISSUE-001: Scan spec docs

**Description:** The feature shall parse the AES spec docs named in the discovery JSON into a ScanOutput document with `rows`, `fr`, `fr_groups`, `rollups`, per-doc `docs` bookkeeping, and `warnings`.

#### Business Logic
- The discovery JSON shape is `{"root": [...], "features": [{"name", "dir", "docs"}]}`.
- A row table has an ID (or Branch) column plus a State column and no Feature column.
- A roll-up table has a Feature column plus a State column.
- An aes-docs entry table is an `FR/DS/DT/PR-...` H2-H4 heading inside a status section followed by an `| Aspect | Detail |` table.
- Entry rows carry no `next_action` key.
- The discovery path is auto-derived from `--path`: `docs/feature_schema.json` is the canonical location; a missing file falls back to a minimal empty discovery written into the per-run artifact dir.

#### Edge Cases
- A Roadmap Status entry without a feature Backlog link logs a warning and records the PR as referenced.
- An unreadable doc yields an empty row list and an `unreadable` warning.

#### Technical Specification
| Aspect | Detail |
|--------|--------|
| **Input** | `path` (repo root); source: CLI `--path` flag |
| **Output** | ScanOutput JSON object written to the per-run `scan_out` artifact |
| **Protocol** | `IIssueScanProtocol` |
| **Method** | `scan(request)` |
| **Event** | `docs_scanned` |
| **Error** | `OSError` subclasses surface as a classified runtime failure |

#### Test
| Context | When Action | Then Observable Result |
|---------|-------------|------------------------|
| Sample repo fixture | Call scan with `--path` pointing at the fixture | ScanOutput JSON with rows, fr_groups, rollups, and docs is produced |

#### Metric
| Target Metric | Value |
|---------------|-------|
| Scan correctness | 100% of fixture rows extracted |

### FR-ISSUE-002: Classify rows (internal step)

**Description:** Internal pipeline step folded into `run`. Applies the deterministic pre-verifier classification table to a ScanOutput document. Not a user-facing subcommand.

#### Business Logic
- `incomplete` — state in {Ready, In Progress, In Review}.
- `skip_next_action` — the row has a Next Action column and the cell is empty or exactly one word `none` / `<skip>`.
- `proof_demand` — Done row (no-trust is the only posture).
- Orphans are the set difference in both directions per feature group.
- Roll-up mismatch is claimed state != effective (worst) state.

#### Edge Cases
- A null `next_action` coerces to the empty-cell skip path.
- A roll-up feature in path form resolves to its bare-name row group.

#### Technical Specification
| Aspect | Detail |
|--------|--------|
| **Input** | `scan_out` from the same `IssueContext`; internal call |
| **Output** | ClassifyOutput JSON object written to the per-run `classify_out` artifact |
| **Protocol** | `IIssueClassifyProtocol` |
| **Method** | `classify(request)` |
| **Event** | `rows_classified` |
| **Error** | `SystemExit` on an invalid `--today` |

#### Test
| Context | When Action | Then Observable Result |
|---------|-------------|------------------------|
| ScanOutput with mixed states | Call classify | Each row carries a deterministic classification and effective state |

#### Metric
| Target Metric | Value |
|---------------|-------|
| Classification determinism | 100% reproducible for a fixed `today` |

### FR-ISSUE-003: Run the pipeline

**Description:** The feature shall drive scan -> classify -> (zero-trust verify) -> open issues -> ledger + report -> validate for one repo. This is the main user-facing subcommand.

#### Business Logic
- One issue is opened per feature folder, labelled `spec-issue` plus the dominant actionable category.
- Every actionable row gets a ledger entry with a non-empty `closing_condition`.
- The run report carries `rows_scanned`, `actionable_verdict_count`, `pending_infra`, and `invariant_ok`.
- A cache check skips the scan when every discovery doc is cached with a matching sha256.
- All artifact paths (discovery, scan_out, classify_out, ledger, report) are auto-derived from `--path` via `IssueContext`, each in its own `<run-id>/` subdir under `~/develop/<repo>/issue-worker/`.
- No-trust is the only classification posture; every Done row is re-verified against its three proofs before it is skipped.

#### Edge Cases
- `gh issue create` returning no id exits 1 with no zero-issue ledger rows.
- A `GhAuthError` / `GhRateLimited` exits 1.
- A validate violation exits 1.

#### Technical Specification
| Aspect | Detail |
|--------|--------|
| **Input** | `path` (repo root), `dry_run`; source: CLI `--path` and `--dry-run` flags |
| **Output** | Process exit code; report JSON at the per-run `report` artifact path |
| **Protocol** | `IIssueRunProtocol` |
| **Method** | `run(request)` |
| **Event** | `issues_created` |
| **Error** | `GhAuthError`, `GhRateLimited`, `RuntimeError` -> exit 1 |

#### Test
| Context | When Action | Then Observable Result |
|---------|-------------|------------------------|
| Sample repo fixture, dry-run | Call run with `--dry-run` | Exit 0, report written, no ledger, no gh call |
| Sample repo fixture, live (gh monkeypatched) | Call run | Exit 0, ledger + report written, one issue per folder |

#### Metric
| Target Metric | Value |
|---------------|-------|
| Dry-run exit correctness | 100% exit 0 with report |

### FR-ISSUE-004: Validate the run

**Description:** The feature shall run the six post-run invariant checks over the ledger and run report.

#### Business Logic
- Checks 5 and 6 are `deferred-to-report` without `--report`.
- A rate limit during `--gh` is `deferred-gh-rate-limited`, not a violation.
- Exit 0 when no violations (or only deferred items), exit 1 otherwise.
- The ledger and report paths are auto-derived from `--path`: the most recent `<run-id>/` subdir under the repo's issue-worker base is read back.

#### Edge Cases
- A malformed ledger line is a `ledger`-field violation.
- A half-written report (no `pending_infra`) defers check 5.

#### Technical Specification
| Aspect | Detail |
|--------|--------|
| **Input** | `path` (repo root); source: CLI `--path` flag |
| **Output** | Validate report JSON object printed to stdout |
| **Protocol** | `IIssueValidateProtocol` |
| **Method** | `validate(request)` |
| **Event** | `checks_run` |
| **Error** | `GhAuthError` -> exit 1 |

#### Test
| Context | When Action | Then Observable Result |
|---------|-------------|------------------------|
| Valid sample ledger | Call validate | Exit 0, all checks ok or deferred |

#### Metric
| Target Metric | Value |
|---------------|-------|
| Invariant coverage | 6 checks |

### FR-ISSUE-005: Verify Done rows (internal step)

**Description:** Internal pipeline step folded into `run` (no-trust mode only). Re-checks every Done row's evidence against the three proofs (verification command, pass/fail result, commit SHA). Not a user-facing subcommand.

#### Business Logic
- A Done row missing any proof becomes `unverified`.
- A Done row with all three proofs is confirmed as `skip`.
- Non-Done rows pass through untouched.

#### Edge Cases
- A missing scan output exits 1.
- A malformed scan JSON exits 1.

#### Technical Specification
| Aspect | Detail |
|--------|--------|
| **Input** | `scan_out` from the same `IssueContext`; internal call |
| **Output** | Verdict document (or merged classify document) |
| **Protocol** | `IIssueVerifyProtocol` |
| **Method** | `verify(request)` |
| **Event** | `rows_verified` |
| **Error** | Missing/unreadable scan output -> exit 1 |

#### Test
| Context | When Action | Then Observable Result |
|---------|-------------|------------------------|
| Done row with all three proofs | Call verify | Row confirmed as `skip` |

#### Metric
| Target Metric | Value |
|---------------|-------|
| Proof detection | 3 proofs (command, result, commit) |

### FR-ISSUE-006: Cache discovery + scan

**Description:** The feature shall maintain an XDG discovery + scan cache keyed on sha256(content).

#### Business Logic
- The cache lives at `${XDG_DATA_HOME:-$HOME/.local/share}/task-tracker/<repo-hash>.json`.
- `--refresh` rewrites the cache and emits the extended feature_schema.
- Each docs entry becomes `{"path": ..., "cached": true|false}`.
- The discovery path is auto-derived from `--path`.

#### Edge Cases
- An unreadable or corrupt cache file is silently rebuilt.

#### Technical Specification
| Aspect | Detail |
|--------|--------|
| **Input** | `path` (repo root); source: CLI `--path` flag |
| **Output** | Extended feature_schema with per-doc `{path, cached}` |
| **Protocol** | `IIssueCacheProtocol` |
| **Method** | `cache(request)` |
| **Event** | `cache_refreshed` |
| **Error** | Discovery file missing -> exit 1 |

#### Test
| Context | When Action | Then Observable Result |
|---------|-------------|------------------------|
| Fresh XDG data home | Call cache | Cache file written; re-read reports cached true |

#### Metric
| Target Metric | Value |
|---------------|-------|
| Cache key length | 12 hex chars |

### FR-ISSUE-007: Ledger read-back + invariants

**Description:** The feature shall read the JSONL ledger back into typed entries and run the shared invariant engine (checks 1-4) over them.

#### Business Logic
- Each JSONL line parses into a typed `LedgerEntry`.
- The invariant engine reports `class`, `action`, `closing_condition`, `proof.evidence`, and `issue` violations.
- The ledger path is auto-derived from `--path`: the most recent `<run-id>/` subdir under the repo's issue-worker base is read back.

#### Edge Cases
- A malformed line surfaces as a `ledger`-field violation.

#### Technical Specification
| Aspect | Detail |
|--------|--------|
| **Input** | `path` (repo root); source: CLI `--path` flag |
| **Output** | `{entries, violations, violations_count}` JSON object |
| **Protocol** | `IIssueLedgerProtocol` |
| **Method** | `ledger(request)` |
| **Event** | `ledger_read` |
| **Error** | Missing ledger file -> `OSError` |

#### Test
| Context | When Action | Then Observable Result |
|---------|-------------|------------------------|
| Valid sample ledger | Call ledger | Entries parsed, no violations |

#### Metric
| Target Metric | Value |
|---------------|-------|
| Invariant checks | 4 (shape, closing-condition, evidence, issue) |

## Public Interface

| Aspect | Detail |
|--------|--------|
| Agent | `IssueAgent` |
| Aggregate | `IIssueAggregate` |
| Method | `execute(request)` |
| Request | `IssueRequest(action, path, dry_run)` |
| Response | `IssueResult(payload, exit_code)` |
| CLI | `sdc issue <scan|run|validate|cache|ledger> --path <repo>` (run also accepts `--dry-run`) |

## Reference

| Artifact | Purpose | Link |
|----------|---------|------|
| PRD | Business goals, user stories, and scope | [PRD.md](../../PRD.md) |
| Backlog | Task tracking, epics, and implementation status | [BACKLOG.md](BACKLOG.md) |
| Roadmap | Timeline, phasing, and dependencies | [ROADMAP.md](../../ROADMAP.md) |
| Architecture | System boundaries, tech stack, and infra | [ARCHITECTURE.md](../../ARCHITECTURE.md) |
