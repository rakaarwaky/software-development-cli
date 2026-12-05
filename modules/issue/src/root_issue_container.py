"""Issue composition root — wires the issue capabilities into IssueAgent.

The five user-facing capabilities (scan, run, validate, cache, ledger)
are the agent's seams. The classify and verify capabilities are internal
pipeline steps the run driver folds in; they are no longer wired as
dispatchable agent seams.
"""

from __future__ import annotations

from issue.src.contract_issue_aggregate import IIssueAggregate

from modules.issue.src.agent_issue_orchestrator import IssueAgent
from modules.issue.src.capabilities_issue_cache import CapabilitiesIssueCache
from modules.issue.src.capabilities_issue_ledger import CapabilitiesIssueLedger
from modules.issue.src.capabilities_issue_run import CapabilitiesIssueRun
from modules.issue.src.capabilities_issue_scan import CapabilitiesIssueScan
from modules.issue.src.capabilities_issue_validate import CapabilitiesIssueValidate


class IssueContainer:
    """Construct the issue capabilities and orchestrator (wiring only)."""

    def __init__(self) -> None:
        self._orchestrator = IssueAgent(
            scan_cap=CapabilitiesIssueScan(),
            run_cap=CapabilitiesIssueRun(),
            validate_cap=CapabilitiesIssueValidate(),
            cache_cap=CapabilitiesIssueCache(),
            ledger_cap=CapabilitiesIssueLedger(),
        )

    @property
    def aggregate(self) -> IIssueAggregate:
        return self._orchestrator


def create_issue_feature() -> IIssueAggregate:
    """Fully-wired issue feature aggregate (factory for entry / DI)."""
    return IssueContainer().aggregate
