# BACKLOG — Issue Worker

## Progress Overview

The issue-worker pipeline is ported into an AES feature module with a
2-command architecture: `sdc issue scan` parses AES spec docs into
PR-grouped JSON, and `sdc issue open` reads an LLM-written issue.json
file and opens GitHub issues grouped by pr_id. Classification and
verification are delegated to the LLM agent; the CLI only scans state
and opens issues. No dry-run mode; valid input opens issues
immediately.

## Backlog Status

### FR-ISSUE-001: Scan spec docs

| Aspect | Detail |
|--------|--------|
| State | Done |
| Done | `capabilities_issue_scan.py` parses AES spec docs into PR-grouped ScanOutput JSON; slimmed to `{"prs": [...]}` on the surface |
| In Progress | None |
| Risk | None |
| Updated | 2026-12-05 |

### FR-ISSUE-002: Open GitHub issues

| Aspect | Detail |
|--------|--------|
| State | Done |
| Done | `capabilities_issue_open.py` reads LLM-written issue.json, validates structure, groups by pr_id, and calls `gh issue create` per group; no dry-run |
| In Progress | None |
| Risk | None |
| Updated | 2026-12-05 |

## Reference

- [ARCHITECTURE.md](../../ARCHITECTURE.md)
- [FRD.md](FRD.md)
- [PRD.md](../../PRD.md)
- [ROADMAP.md](../../ROADMAP.md)
