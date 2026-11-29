"""Issue-domain capability contracts (AES contract layer, ABC).

Seven capability seams for the issue-worker pipeline, one per script:
  IIssueScanProtocol     — parse AES spec docs into ScanOutput JSON
  IIssueClassifyProtocol — classify ScanOutput rows deterministically
  IIssueRunProtocol      — scan → classify → open issues → ledger + report
  IIssueValidateProtocol — post-run invariant checker
  IIssueVerifyProtocol   — zero-trust Done-row verifier
  IIssueCacheProtocol    — discovery + scan cache (XDG, sha256-keyed)
  IIssueLedgerProtocol   — JSONL ledger reader / writer + invariant engine
"""

from __future__ import annotations

from abc import ABC, abstractmethod

from shared.src.issue.taxonomy_issue_request import IssueRequest, IssueResult


class IIssueScanProtocol(ABC):
    """Scan capability seam."""

    @abstractmethod
    def scan(self, request: IssueRequest) -> IssueResult:
        """Parse the discovery docs; return the ScanOutput document."""
        ...


class IIssueClassifyProtocol(ABC):
    """Classify capability seam."""

    @abstractmethod
    def classify(self, request: IssueRequest) -> IssueResult:
        """Classify a ScanOutput document; return the ClassifyOutput."""
        ...


class IIssueRunProtocol(ABC):
    """Run capability seam (the full pipeline driver)."""

    @abstractmethod
    def run(self, request: IssueRequest) -> IssueResult:
        """Drive scan → classify → issues → ledger + report → validate."""
        ...


class IIssueValidateProtocol(ABC):
    """Validate capability seam."""

    @abstractmethod
    def validate(self, request: IssueRequest) -> IssueResult:
        """Run the post-run invariant checks; return the report."""
        ...


class IIssueVerifyProtocol(ABC):
    """Verify capability seam (zero-trust Done-row checks)."""

    @abstractmethod
    def verify(self, request: IssueRequest) -> IssueResult:
        """Re-verify Done rows; return the verdict document."""
        ...


class IIssueCacheProtocol(ABC):
    """Cache capability seam."""

    @abstractmethod
    def cache(self, request: IssueRequest) -> IssueResult:
        """Compute the extended feature_schema with per-doc cache flags."""
        ...


class IIssueLedgerProtocol(ABC):
    """Ledger capability seam."""

    @abstractmethod
    def ledger(self, request: IssueRequest) -> IssueResult:
        """Read the ledger back and run the invariant engine over it."""
        ...


__all__ = [
    "IIssueCacheProtocol",
    "IIssueClassifyProtocol",
    "IIssueLedgerProtocol",
    "IIssueRunProtocol",
    "IIssueScanProtocol",
    "IIssueValidateProtocol",
    "IIssueVerifyProtocol",
]

_layer_symbols = {
    "IIssueCacheProtocol": IIssueCacheProtocol,
    "IIssueClassifyProtocol": IIssueClassifyProtocol,
    "IIssueLedgerProtocol": IIssueLedgerProtocol,
    "IIssueRunProtocol": IIssueRunProtocol,
    "IIssueScanProtocol": IIssueScanProtocol,
    "IIssueValidateProtocol": IIssueValidateProtocol,
    "IIssueVerifyProtocol": IIssueVerifyProtocol,
}