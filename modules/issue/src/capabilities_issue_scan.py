"""Issue scan capability (AES capabilities layer).

Implements IIssueScanProtocol: thin wrapper over the shared
``utility_issue_scan`` utility. The scan reads the discovery JSON the
context auto-derives from the repo root and scans every feature.
"""

from __future__ import annotations

from issue.src.contract_issue_protocol import IIssueScanProtocol
from issue.src.taxonomy_issue_request import IssueRequest, IssueResult
from issue.src.utility_issue_helper import resolve_issue_context
from issue.src.utility_issue_scan import run_scan

# ─── Block 1: Module Declaration ───────────────────────────────────────


class CapabilitiesIssueScan(IIssueScanProtocol):
    """Scan capability."""

    # ─── Block 2: Module Contract ──────────────────────────────────────

    def scan(self, request: IssueRequest) -> IssueResult:
        ctx = resolve_issue_context(request.path)
        full_payload = run_scan(
            str(ctx.repo_root),
            str(ctx.discovery),
            out=str(ctx.scan_out),
        )
        slim = {"prs": full_payload.get("prs", [])}
        return IssueResult(payload=slim, exit_code=0)

    # ─── Block 3: Module Helpers ───────────────────────────────────────

    def __repr__(self) -> str:
        return "CapabilitiesIssueScan()"
