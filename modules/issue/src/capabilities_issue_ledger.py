"""Issue ledger capability (AES capabilities layer).

Implements IIssueLedgerProtocol: reads the JSONL ledger back into typed
entries and runs the shared invariant engine (checks 1-4) over them.
The reader / writer and invariant engine live in the shared kernel
(``utility_issue_ledger``) so both this capability and the run /
validate capabilities share one implementation. The ledger path is
auto-derived from the most recent per-run artifact directory.
"""

from __future__ import annotations

from typing import Any

from issue.src.contract_issue_protocol import IIssueLedgerProtocol
from issue.src.taxonomy_issue_request import IssueRequest, IssueResult
from issue.src.utility_issue_helper import latest_artifact_dir
from issue.src.utility_issue_ledger import (
    read_ledger,
    verify_ledger_invariants,
)

# ─── Block 1: Module Declaration ───────────────────────────────────────


class CapabilitiesIssueLedger(IIssueLedgerProtocol):
    """Ledger capability: JSONL reader / writer + invariant engine."""

    # ─── Block 2: Module Contract ──────────────────────────────────────

    def ledger(self, request: IssueRequest) -> IssueResult:
        latest = latest_artifact_dir(request.path)
        if latest is None:
            return IssueResult(payload={}, exit_code=1)
        path = latest / "task-tracker-ledger.jsonl"
        if not path.is_file():
            return IssueResult(payload={}, exit_code=1)
        entries = read_ledger(path)
        violations = verify_ledger_invariants(entries)
        payload: dict[str, Any] = {
            "entries": [dict(e) for e in entries],
            "violations": [v._asdict() for v in violations],
            "violations_count": len(violations),
        }
        return IssueResult(payload=payload, exit_code=0)

    # ─── Block 3: Module Helpers ───────────────────────────────────────

    def __repr__(self) -> str:
        return "CapabilitiesIssueLedger()"
