"""Issue-domain capability contracts (AES contract layer, ABC).

Two user-facing capability seams for the 2-command issue CLI:
  IIssueScanProtocol — parse AES spec docs into PR-grouped JSON
  IIssueOpenProtocol — read LLM-written issue.json, open GitHub issues

The old 5-command pipeline (classify, run, validate, cache, ledger)
is removed. Classification and verification are delegated to the LLM
agent; the CLI only scans state and opens issues.
"""

from __future__ import annotations

from abc import ABC, abstractmethod

from issue.src.taxonomy_issue_request import IssueRequest, IssueResult


class IIssueScanProtocol(ABC):
    """Scan capability seam."""

    @abstractmethod
    def scan(self, request: IssueRequest) -> IssueResult:
        """Parse the discovery docs; return the PR-grouped ScanOutput."""
        ...


class IIssueOpenProtocol(ABC):
    """Open capability seam."""

    @abstractmethod
    def open(self, request: IssueRequest) -> IssueResult:
        """Read issue.json, validate, and open GitHub issues grouped by pr_id."""
        ...


__all__ = [
    "IIssueOpenProtocol",
    "IIssueScanProtocol",
]

_layer_symbols = {
    "IIssueOpenProtocol": IIssueOpenProtocol,
    "IIssueScanProtocol": IIssueScanProtocol,
}
