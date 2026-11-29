"""Issue ledger capability (AES capabilities layer).

Implements IIssueLedgerProtocol: reads the JSONL ledger back into typed
entries and runs the shared invariant engine (checks 1-4) over them.
The reader / writer and invariant engine live in the shared kernel
(``utility_issue_ledger``) so both this capability and the run /
validate capabilities share one implementation.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from shared.src.issue.contract_issue_protocol import IIssueLedgerProtocol
from shared.src.issue.taxonomy_issue_request import IssueRequest, IssueResult
from shared.src.issue.utility_issue_ledger import (
    read_ledger,
    verify_ledger_invariants,
)

# ─── Block 1: Module Declaration ───────────────────────────────────────


class CapabilitiesIssueLedger(IIssueLedgerProtocol):
    """Ledger capability: JSONL reader / writer + invariant engine."""

    # ─── Block 2: Module Contract ──────────────────────────────────────

    def ledger(self, request: IssueRequest) -> IssueResult:
        path = Path(request.ledger)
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