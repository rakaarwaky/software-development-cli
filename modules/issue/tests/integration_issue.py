"""Integration tests for issue module and DI wiring.

Proves: module / crate / package + DI wiring.
"""

from __future__ import annotations

from unittest.mock import MagicMock

from cli.src.surface_sdc_command import reset_capabilities, set_capabilities
from issue.src.agent_issue_orchestrator import IssueAgent
from issue.src.capabilities_issue_cache import CapabilitiesIssueCache
from issue.src.capabilities_issue_classify import CapabilitiesIssueClassify
from issue.src.capabilities_issue_ledger import CapabilitiesIssueLedger
from issue.src.capabilities_issue_run import CapabilitiesIssueRun
from issue.src.capabilities_issue_scan import CapabilitiesIssueScan
from issue.src.capabilities_issue_validate import CapabilitiesIssueValidate
from issue.src.capabilities_issue_verify import CapabilitiesIssueVerify
from shared.src.issue.contract_issue_aggregate import IIssueAggregate


def _make_agent() -> IssueAgent:
    return IssueAgent(
        scan_cap=CapabilitiesIssueScan(),
        classify_cap=CapabilitiesIssueClassify(),
        run_cap=CapabilitiesIssueRun(),
        validate_cap=CapabilitiesIssueValidate(),
        verify_cap=CapabilitiesIssueVerify(),
        cache_cap=CapabilitiesIssueCache(),
        ledger_cap=CapabilitiesIssueLedger(),
    )


class TestIssueDIWiring:
    """Issue capabilities wired through root container and surface."""

    def test_root_container_wires_all_capabilities(self) -> None:
        from issue.src.root_issue_container import IssueContainer

        container = IssueContainer()
        assert isinstance(container.aggregate, IIssueAggregate)

    def test_set_capabilities_accepts_issue_aggregate(self) -> None:
        reset_capabilities()
        set_capabilities(
            host=MagicMock(),
            memory=MagicMock(),
            planner=MagicMock(),
            issue=_make_agent(),
        )

    def test_root_container_create_issue_feature_is_callable(self) -> None:
        from issue.src.root_issue_container import create_issue_feature

        feature = create_issue_feature()
        assert callable(getattr(feature, "dispatch", None))