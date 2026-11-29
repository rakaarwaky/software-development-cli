"""Issue scan capability (AES capabilities layer).

Implements IIssueScanProtocol: thin wrapper over the shared ``utility_issue_scan`` utility.
"""

from __future__ import annotations

from shared.src.issue.contract_issue_protocol import IIssueScanProtocol
from shared.src.issue.taxonomy_issue_request import IssueRequest, IssueResult
from shared.src.issue.utility_issue_scan import run_scan

# ─── Block 1: Module Declaration ───────────────────────────────────────


class CapabilitiesIssueScan(IIssueScanProtocol):
    """Scan capability."""

    # ─── Block 2: Module Contract ──────────────────────────────────────

    def scan(self, request: IssueRequest) -> IssueResult:
        payload = run_scan(
            request.repo_root,
            request.discovery,
            out=request.out or None,
            features_filter=request.features or None,
        )
        return IssueResult(payload=payload, exit_code=0)

    # ─── Block 3: Module Helpers ───────────────────────────────────────

    def __repr__(self) -> str:
        return "CapabilitiesIssueScan()"
