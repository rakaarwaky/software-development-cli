"""E2E tests for the issue feature.

Proves: full request lifecycle over the two user-facing actions.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from issue.src.agent_issue_orchestrator import IssueAgent
from issue.src.capabilities_issue_open import CapabilitiesIssueOpen
from issue.src.capabilities_issue_scan import CapabilitiesIssueScan
from issue.src.taxonomy_issue_request import IssueRequest


def _make_orchestrator() -> IssueAgent:
    return IssueAgent(
        scan_cap=CapabilitiesIssueScan(),
        open_cap=CapabilitiesIssueOpen(),
    )


class TestIssueE2E:
    """Full lifecycle over the two user-facing actions."""

    def test_scan_returns_output(self) -> None:
        agent = _make_orchestrator()
        repo_root = Path(__file__).resolve().parent / "fixtures" / "sample_repo"
        result = agent.dispatch(IssueRequest(action="scan", path=str(repo_root)))
        assert result is not None

    def test_open_missing_file_returns_violation(self) -> None:
        agent = _make_orchestrator()
        result = agent.dispatch(IssueRequest(action="open", path="/nonexistent/issue.json"))
        assert result.exit_code == 1
        assert "violations" in result.payload

    def test_unknown_action_raises_usage_error(self) -> None:
        agent = _make_orchestrator()
        with pytest.raises(Exception) as exc_info:
            agent.dispatch(IssueRequest(action="bogus"))
        assert "unknown" in str(exc_info.value) and "bogus" in str(exc_info.value)
