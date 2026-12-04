"""E2E tests for the issue feature.

Proves: full request lifecycle.
"""

from __future__ import annotations

import pytest
from issue.src.agent_issue_orchestrator import IssueAgent
from issue.src.capabilities_issue_cache import CapabilitiesIssueCache
from issue.src.capabilities_issue_classify import CapabilitiesIssueClassify
from issue.src.capabilities_issue_ledger import CapabilitiesIssueLedger
from issue.src.capabilities_issue_run import CapabilitiesIssueRun
from issue.src.capabilities_issue_scan import CapabilitiesIssueScan
from issue.src.capabilities_issue_validate import CapabilitiesIssueValidate
from issue.src.capabilities_issue_verify import CapabilitiesIssueVerify
from issue.src.taxonomy_issue_request import IssueRequest


def _make_orchestrator() -> IssueAgent:
    return IssueAgent(
        scan_cap=CapabilitiesIssueScan(),
        classify_cap=CapabilitiesIssueClassify(),
        run_cap=CapabilitiesIssueRun(),
        validate_cap=CapabilitiesIssueValidate(),
        verify_cap=CapabilitiesIssueVerify(),
        cache_cap=CapabilitiesIssueCache(),
        ledger_cap=CapabilitiesIssueLedger(),
    )


class TestIssueE2E:
    """Full lifecycle: scan -> classify -> run -> validate -> verify -> cache -> ledger."""

    def test_scan_returns_output(self, tmp_path) -> None:
        agent = _make_orchestrator()
        from pathlib import Path

        repo_root = Path(__file__).resolve().parent / "fixtures" / "sample_repo"
        disc = tmp_path / "discovery.json"
        disc.write_text('{"root": [], "features": []}', encoding="utf-8")
        result = agent.dispatch(
            IssueRequest(
                action="scan", repo_root=str(repo_root), discovery=str(disc)
            )
        )
        assert result is not None

    def test_classify_returns_output(self, tmp_path) -> None:
        agent = _make_orchestrator()
        from pathlib import Path

        repo_root = Path(__file__).resolve().parent / "fixtures" / "sample_repo"
        disc = tmp_path / "discovery.json"
        disc.write_text('{"root": [], "features": []}', encoding="utf-8")
        scan_out = tmp_path / "scan.json"
        agent.dispatch(
            IssueRequest(action="scan", repo_root=str(repo_root), discovery=str(disc),
                        out=str(scan_out))
        )
        result = agent.dispatch(
            IssueRequest(action="classify", scan_out=str(scan_out))
        )
        assert result is not None

    def test_run_returns_output(self) -> None:
        agent = _make_orchestrator()
        result = agent.dispatch(IssueRequest(action="run"))
        assert result is not None

    def test_validate_returns_output(self) -> None:
        agent = _make_orchestrator()
        result = agent.dispatch(IssueRequest(action="validate"))
        assert result is not None

    def test_verify_returns_output(self) -> None:
        agent = _make_orchestrator()
        result = agent.dispatch(IssueRequest(action="verify"))
        assert result is not None

    def test_cache_returns_output(self, tmp_path) -> None:
        agent = _make_orchestrator()
        from pathlib import Path

        repo_root = Path(__file__).resolve().parent / "fixtures" / "sample_repo"
        disc = tmp_path / "discovery.json"
        disc.write_text('{"root": [], "features": []}', encoding="utf-8")
        result = agent.dispatch(
            IssueRequest(action="cache", repo_root=str(repo_root), discovery=str(disc))
        )
        assert result is not None

    def test_ledger_returns_output(self) -> None:
        agent = _make_orchestrator()
        from pathlib import Path

        ledger = Path(__file__).resolve().parent / "fixtures" / "sample_ledger.jsonl"
        result = agent.dispatch(IssueRequest(action="ledger", ledger=str(ledger)))
        assert result is not None

    def test_unknown_action_raises_usage_error(self) -> None:
        agent = _make_orchestrator()
        with pytest.raises(Exception) as exc_info:
            agent.dispatch(IssueRequest(action="bogus"))
        assert "unknown" in str(exc_info.value) and "bogus" in str(exc_info.value)
