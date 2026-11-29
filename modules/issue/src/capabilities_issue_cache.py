"""Issue cache capability (AES capabilities layer).

Implements IIssueCacheProtocol: thin wrapper over the shared ``utility_issue_cache`` utility.
"""

from __future__ import annotations

from shared.src.issue.contract_issue_protocol import IIssueCacheProtocol
from shared.src.issue.taxonomy_issue_request import IssueRequest, IssueResult
from shared.src.issue.utility_issue_cache import check

# ─── Block 1: Module Declaration ───────────────────────────────────────


class CapabilitiesIssueCache(IIssueCacheProtocol):
    """Cache capability."""

    # ─── Block 2: Module Contract ──────────────────────────────────────

    def cache(self, request: IssueRequest) -> IssueResult:
        from pathlib import Path
        result = check(
            Path(request.repo_root).resolve(),
            Path(request.discovery),
            out=request.out or None,
            refresh=request.refresh,
        )
        return IssueResult(payload=result, exit_code=0)

    # ─── Block 3: Module Helpers ───────────────────────────────────────

    def __repr__(self) -> str:
        return "CapabilitiesIssueCache()"
