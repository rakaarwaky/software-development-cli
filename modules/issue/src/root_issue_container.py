"""Issue composition root — wires the two capabilities into IssueAgent.

The two user-facing capabilities (scan, open) are the agent's
dispatchable seams. Classification and verification are delegated
to the LLM agent; the CLI only scans state and opens issues.
"""

from __future__ import annotations

from issue.src.contract_issue_aggregate import IIssueAggregate
from issue.src.taxonomy_issue_constant import FR_ID_RE
from issue.src.taxonomy_issue_vo import DocIds

from modules.issue.src.agent_issue_orchestrator import IssueAgent
from modules.issue.src.capabilities_issue_open import CapabilitiesIssueOpen
from modules.issue.src.capabilities_issue_scan import CapabilitiesIssueScan


class IssueContainer:
    """Construct the issue capabilities and orchestrator (wiring only)."""

    #: Scan pattern consumed from the taxonomy layer (AES501).
    FR_ID_RE = FR_ID_RE

    #: Scan data shape consumed from the taxonomy layer (AES501).
    DocIds = DocIds

    def __init__(self) -> None:
        self._orchestrator = IssueAgent(
            scan_cap=CapabilitiesIssueScan(),
            open_cap=CapabilitiesIssueOpen(),
        )

    @property
    def aggregate(self) -> IIssueAggregate:
        return self._orchestrator


def create_issue_feature() -> IIssueAggregate:
    """Fully-wired issue feature aggregate (factory for entry / DI)."""
    return IssueContainer().aggregate
