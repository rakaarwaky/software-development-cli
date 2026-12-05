"""Contract tests for issue protocols.

Verifies that issue capabilities implement their protocol interfaces:
- IIssueScanProtocol
- IIssueOpenProtocol
"""

from __future__ import annotations

from issue.src.contract_issue_aggregate import IIssueAggregate
from issue.src.contract_issue_protocol import (
    IIssueOpenProtocol,
    IIssueScanProtocol,
)


class TestIssueScanProtocol:
    """IIssueScanProtocol contract: scan method exists."""

    def test_capabilities_issue_scan_implements_protocol(self) -> None:
        from issue.src.capabilities_issue_scan import CapabilitiesIssueScan

        cap = CapabilitiesIssueScan()
        assert isinstance(cap, IIssueScanProtocol)

    def test_capabilities_issue_scan_has_scan_method(self) -> None:
        from issue.src.capabilities_issue_scan import CapabilitiesIssueScan

        cap = CapabilitiesIssueScan()
        assert hasattr(cap, "scan")
        assert callable(cap.scan)


class TestIssueOpenProtocol:
    """IIssueOpenProtocol contract: open method exists."""

    def test_capabilities_issue_open_implements_protocol(self) -> None:
        from issue.src.capabilities_issue_open import CapabilitiesIssueOpen

        cap = CapabilitiesIssueOpen()
        assert isinstance(cap, IIssueOpenProtocol)

    def test_capabilities_issue_open_has_open_method(self) -> None:
        from issue.src.capabilities_issue_open import CapabilitiesIssueOpen

        cap = CapabilitiesIssueOpen()
        assert hasattr(cap, "open")
        assert callable(cap.open)


class TestIssueRootContainerContract:
    """Issue container exposes IIssueAggregate."""

    def test_create_issue_feature_returns_aggregate(self) -> None:
        from issue.src.root_issue_container import IssueContainer

        feature = IssueContainer().aggregate
        assert isinstance(feature, IIssueAggregate)
