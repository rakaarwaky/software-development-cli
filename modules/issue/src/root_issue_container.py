"""Issue composition root — wires the seven capabilities into IssueAgent."""

from __future__ import annotations

from shared.src.issue.contract_issue_aggregate import IIssueAggregate

from modules.issue.src.agent_issue_orchestrator import IssueAgent
from modules.issue.src.capabilities_issue_cache import CapabilitiesIssueCache
from modules.issue.src.capabilities_issue_classify import CapabilitiesIssueClassify
from modules.issue.src.capabilities_issue_ledger import CapabilitiesIssueLedger
from modules.issue.src.capabilities_issue_run import CapabilitiesIssueRun
from modules.issue.src.capabilities_issue_scan import CapabilitiesIssueScan
from modules.issue.src.capabilities_issue_validate import CapabilitiesIssueValidate
from modules.issue.src.capabilities_issue_verify import CapabilitiesIssueVerify


class IssueContainer:
    """Construct the issue capabilities and orchestrator (wiring only)."""

    def __init__(self) -> None:
        self._orchestrator = IssueAgent(
            scan_cap=CapabilitiesIssueScan(),
            classify_cap=CapabilitiesIssueClassify(),
            run_cap=CapabilitiesIssueRun(),
            validate_cap=CapabilitiesIssueValidate(),
            verify_cap=CapabilitiesIssueVerify(),
            cache_cap=CapabilitiesIssueCache(),
            ledger_cap=CapabilitiesIssueLedger(),
        )

    @property
    def aggregate(self) -> IIssueAggregate:
        return self._orchestrator


def create_issue_feature() -> IIssueAggregate:
    """Fully-wired issue feature aggregate (factory for entry / DI)."""
    return IssueContainer().aggregate