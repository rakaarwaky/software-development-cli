# FRD — Issue Worker

## Feature Overview

```text
[Surface] --> [IssueAgent] --> [CapabilitiesIssueScan / CapabilitiesIssueOpen]
[IssueAgent] --> [IIssueAggregate] (contract)
[CapabilitiesIssueScan] --> [IIssueScanProtocol] (contract)
[CapabilitiesIssueOpen] --> [IIssueOpenProtocol] (contract)
[Surface] --> [utility_issue_helper] (shared stateless logic)
```

The **Issue Worker** feature ports the `issue-worker` skill pipeline into
an AES feature module. It exposes two user-facing subcommands: `scan`
(parse AES spec docs into PR-grouped JSON) and `open` (read an
LLM-written issue.json file and open GitHub issues grouped by pr_id).
Classification and verification are delegated to the LLM agent; the CLI
only scans state and opens issues.

## Functional Requirements

### FR-ISSUE-001: Scan spec docs

**Description:** The feature shall parse the AES spec docs named in the discovery JSON into a PR-grouped ScanOutput document with `rows`, `fr_groups`, `rollups`, per-doc `docs` bookkeeping, and `warnings`.

#### Business Logic
- The discovery JSON shape is `{"root": [...], "features": [{"name", "dir", "docs"}]}`.
- The discovery path is auto-derived from `--path`: `docs/feature_schema.json` is the canonical location; a missing file falls back to a minimal empty discovery written into the per-run artifact dir.
- The scan output is slimmed to `{"prs": [...]}` on the surface.

#### Edge Cases
- An unreadable doc yields an empty row list and an `unreadable` warning.
- A missing discovery file triggers the fallback empty discovery.

#### Technical Specification
| Aspect | Detail |
|--------|--------|
| **Input** | `path` (repo root); source: CLI `--path` flag |
| **Output** | ScanOutput JSON object written to the per-run `scan_out` artifact; surface prints `{"prs": [...]}` |
| **Protocol** | `IIssueScanProtocol` |
| **Method** | `scan(request)` |
| **Event** | `docs_scanned` |
| **Error** | `OSError` subclasses surface as a classified runtime failure |

#### Test
| Context | When Action | Then Observable Result |
|---------|-------------|------------------------|
| Sample repo fixture | Call scan with `--path` pointing at the fixture | ScanOutput JSON with prs is produced |

#### Metric
| Target Metric | Value |
|---------------|-------|
| Scan correctness | 100% of fixture rows extracted |

### FR-ISSUE-002: Open GitHub issues

**Description:** The feature shall read an LLM-written issue.json file, validate its structure, group entries by `pr_id`, and call `gh issue create` per group. One distinct `pr_id` yields one GitHub issue; all FRs under that `pr_id` are aggregated into its body.

#### Business Logic
- `--path` is the absolute path to the issue.json file under `~/develop/<repo>/issue-worker/<run-id>/`.
- Valid input opens issues immediately; there is no dry-run mode.
- Invalid input is rejected with a structured violation list and exit code 1.
- Grouping is by `pr_id`; each group becomes one GitHub issue.

#### Edge Cases
- A missing file returns exit code 1 with `{"violations": ["file not found: ..."]}`.
- Malformed JSON returns exit code 1 with `{"violations": ["invalid JSON: ..."]}`.
- `GhAuthError` / `GhRateLimited` returns exit code 1.
- Valid input opens GitHub issues immediately and irreversibly; no dry-run mode.
  Callers should validate issue.json out-of-band before invoking `sdc issue open`.

#### Technical Specification
| Aspect | Detail |
|--------|--------|
| **Input** | `path` (issue.json file); source: CLI `--path` flag |
| **Output** | Issue creation result JSON printed to stdout; exit code on failure |
| **Protocol** | `IIssueOpenProtocol` |
| **Method** | `open(request)` |
| **Event** | `issues_created` |
| **Error** | `GhAuthError`, `GhRateLimited` -> exit 1 |

#### Test
| Context | When Action | Then Observable Result |
|---------|-------------|------------------------|
| Valid issue.json (gh monkeypatched) | Call open | Exit 0, issues opened per pr_id group |
| Missing issue.json | Call open | Exit 1, violation `file not found` |

#### Metric
| Target Metric | Value |
|---------------|-------|
| Issue creation correctness | 100% of valid groups opened |

## Public Interface

| Aspect | Detail |
|--------|--------|
| Agent | `IssueAgent` |
| Aggregate | `IIssueAggregate` |
| Method | `execute(request)` |
| Request | `IssueRequest(action, path)` |
| Response | `IssueResult(payload, exit_code)` |
| CLI | `sdc issue <scan\|open> --path <repo\|issue.json>` |

## Reference

| Artifact | Purpose | Link |
|----------|---------|------|
| PRD | Business goals, user stories, and scope | [PRD.md](../../PRD.md) |
| Backlog | Task tracking, epics, and implementation status | [BACKLOG.md](BACKLOG.md) |
| Roadmap | Timeline, phasing, and dependencies | [ROADMAP.md](../../ROADMAP.md) |
| Architecture | System boundaries, tech stack, and infra | [ARCHITECTURE.md](../../ARCHITECTURE.md) |
