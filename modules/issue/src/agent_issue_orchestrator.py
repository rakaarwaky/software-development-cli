"""Issue agent orchestrator (AES agent layer).

Routes issue requests to the correct capability by action. Two
user-facing actions: ``scan`` (parse spec docs into PR-grouped JSON)
and ``open`` (read LLM-written issue.json, open GitHub issues).
"""

from __future__ import annotations

from issue.src.contract_issue_aggregate import IIssueAggregate
from issue.src.contract_issue_protocol import (
    IIssueOpenProtocol,
    IIssueScanProtocol,
)
from issue.src.taxonomy_issue_request import IssueRequest, IssueResult
from shared.src.taxonomy_sdc_error import IssueUsageError

_SCAN_ACTION = "scan"
_OPEN_ACTION = "open"

# ─── Block 1: Module Declaration ───────────────────────────────────────


class IssueAgent(IIssueAggregate):
    """Agent orchestrator for the issue feature.

    Routes each issue request to the owning capability seam.
    """

    def __init__(
        self,
        scan_cap: IIssueScanProtocol,
        open_cap: IIssueOpenProtocol,
    ) -> None:
        self._scan = scan_cap
        self._open = open_cap

    # ─── Block 2: Module Contract ──────────────────────────────────────

    def execute(self, request: IssueRequest) -> IssueResult:
        if request.action == _SCAN_ACTION:
            return self._scan.scan(request)
        if request.action == _OPEN_ACTION:
            return self._open.open(request)
        raise IssueUsageError(
            f"issue: unknown action {request.action!r}; expected one of "
            f"scan, open"
        )

    # Backward-compat alias: the aggregate was historically exposed as
    # ``dispatch``; ``execute`` is the canonical name in the contract.
    dispatch = execute

    # ─── Block 3: Module Helpers ───────────────────────────────────────

    @classmethod
    def create(
        cls,
        scan_cap: IIssueScanProtocol,
        open_cap: IIssueOpenProtocol,
    ) -> IssueAgent:
        return cls(
            scan_cap=scan_cap,
            open_cap=open_cap,
        )

    def __repr__(self) -> str:
        return "IssueAgent()"
