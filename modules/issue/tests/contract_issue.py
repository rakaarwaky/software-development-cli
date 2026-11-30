"""Contract tests for issue protocols.

Verifies that issue capabilities implement their protocol interfaces:
- IIssueScanProtocol
- IIssueClassifyProtocol
- IIssueRunProtocol
- IIssueValidateProtocol
- IIssueVerifyProtocol
- IIssueCacheProtocol
- IIssueLedgerProtocol
"""

from __future__ import annotations

from shared.src.issue.contract_issue_aggregate import IIssueAggregate
from shared.src.issue.contract_issue_protocol import (
    IIssueCacheProtocol,
    IIssueClassifyProtocol,
    IIssueLedgerProtocol,
    IIssueRunProtocol,
    IIssueScanProtocol,
    IIssueValidateProtocol,
    IIssueVerifyProtocol,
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


class TestIssueClassifyProtocol:
    """IIssueClassifyProtocol contract: classify method exists."""

    def test_capabilities_issue_classify_implements_protocol(self) -> None:
        from issue.src.capabilities_issue_classify import CapabilitiesIssueClassify

        cap = CapabilitiesIssueClassify()
        assert isinstance(cap, IIssueClassifyProtocol)

    def test_capabilities_issue_classify_has_classify_method(self) -> None:
        from issue.src.capabilities_issue_classify import CapabilitiesIssueClassify

        cap = CapabilitiesIssueClassify()
        assert hasattr(cap, "classify")
        assert callable(cap.classify)


class TestIssueRunProtocol:
    """IIssueRunProtocol contract: run method exists."""

    def test_capabilities_issue_run_implements_protocol(self) -> None:
        from issue.src.capabilities_issue_run import CapabilitiesIssueRun

        cap = CapabilitiesIssueRun()
        assert isinstance(cap, IIssueRunProtocol)

    def test_capabilities_issue_run_has_run_method(self) -> None:
        from issue.src.capabilities_issue_run import CapabilitiesIssueRun

        cap = CapabilitiesIssueRun()
        assert hasattr(cap, "run")
        assert callable(cap.run)


class TestIssueValidateProtocol:
    """IIssueValidateProtocol contract: validate method exists."""

    def test_capabilities_issue_validate_implements_protocol(self) -> None:
        from issue.src.capabilities_issue_validate import CapabilitiesIssueValidate

        cap = CapabilitiesIssueValidate()
        assert isinstance(cap, IIssueValidateProtocol)

    def test_capabilities_issue_validate_has_validate_method(self) -> None:
        from issue.src.capabilities_issue_validate import CapabilitiesIssueValidate

        cap = CapabilitiesIssueValidate()
        assert hasattr(cap, "validate")
        assert callable(cap.validate)


class TestIssueVerifyProtocol:
    """IIssueVerifyProtocol contract: verify method exists."""

    def test_capabilities_issue_verify_implements_protocol(self) -> None:
        from issue.src.capabilities_issue_verify import CapabilitiesIssueVerify

        cap = CapabilitiesIssueVerify()
        assert isinstance(cap, IIssueVerifyProtocol)

    def test_capabilities_issue_verify_has_verify_method(self) -> None:
        from issue.src.capabilities_issue_verify import CapabilitiesIssueVerify

        cap = CapabilitiesIssueVerify()
        assert hasattr(cap, "verify")
        assert callable(cap.verify)


class TestIssueCacheProtocol:
    """IIssueCacheProtocol contract: cache method exists."""

    def test_capabilities_issue_cache_implements_protocol(self) -> None:
        from issue.src.capabilities_issue_cache import CapabilitiesIssueCache

        cap = CapabilitiesIssueCache()
        assert isinstance(cap, IIssueCacheProtocol)

    def test_capabilities_issue_cache_has_cache_method(self) -> None:
        from issue.src.capabilities_issue_cache import CapabilitiesIssueCache

        cap = CapabilitiesIssueCache()
        assert hasattr(cap, "cache")
        assert callable(cap.cache)


class TestIssueLedgerProtocol:
    """IIssueLedgerProtocol contract: ledger method exists."""

    def test_capabilities_issue_ledger_implements_protocol(self) -> None:
        from issue.src.capabilities_issue_ledger import CapabilitiesIssueLedger

        cap = CapabilitiesIssueLedger()
        assert isinstance(cap, IIssueLedgerProtocol)

    def test_capabilities_issue_ledger_has_ledger_method(self) -> None:
        from issue.src.capabilities_issue_ledger import CapabilitiesIssueLedger

        cap = CapabilitiesIssueLedger()
        assert hasattr(cap, "ledger")
        assert callable(cap.ledger)


class TestIssueRootContainerContract:
    """Issue container exposes IIssueAggregate."""

    def test_create_issue_feature_returns_aggregate(self) -> None:
        from issue.src.root_issue_container import IssueContainer

        feature = IssueContainer().aggregate
        assert isinstance(feature, IIssueAggregate)