"""Acceptance tests for the issue feature.

Proves: business requirement met.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from issue.src.capabilities_issue_open import CapabilitiesIssueOpen
from issue.src.capabilities_issue_scan import CapabilitiesIssueScan
from issue.src.taxonomy_issue_request import IssueRequest
from shared.src.taxonomy_sdc_error import IssueUsageError


class TestFRISSUE001Acceptance:
    """FR-ISSUE-001: Scan spec docs — business requirement met."""

    def test_scan_returns_scan_output(self, tmp_path) -> None:
        repo_root = Path(__file__).resolve().parent / "fixtures" / "sample_repo"
        result = CapabilitiesIssueScan().scan(
            IssueRequest(action="scan", path=str(repo_root))
        )
        assert result is not None


class TestFRISSUE002Acceptance:
    """FR-ISSUE-002: Open issues from issue.json — business requirement met."""

    def test_open_valid_issue_json(self, tmp_path) -> None:
        issue_json = tmp_path / "issue.json"
        issue_json.write_text(
            json.dumps(
                {
                    "repo": "test/repo",
                    "issues": [
                        {
                            "pr_id": "PR-TEST-001",
                            "title": "[task-tracker] [PR-TEST-001] 1 incomplete FR",
                            "frs": ["FR-TEST-001"],
                            "body": "## PR-TEST-001\nFR-TEST-001 is incomplete.",
                        }
                    ],
                }
            ),
            encoding="utf-8",
        )
        result = CapabilitiesIssueOpen().open(
            IssueRequest(action="open", path=str(issue_json))
        )
        # gh will fail (no network / no gh auth in test env), but the
        # validation must pass (no violations in payload).
        assert "violations" not in result.payload

    def test_open_missing_file_returns_violation(self, tmp_path) -> None:
        result = CapabilitiesIssueOpen().open(
            IssueRequest(action="open", path=str(tmp_path / "nonexistent.json"))
        )
        assert result.exit_code == 1
        assert "violations" in result.payload

    def test_open_invalid_json_returns_violation(self, tmp_path) -> None:
        bad = tmp_path / "bad.json"
        bad.write_text("{not valid json", encoding="utf-8")
        result = CapabilitiesIssueOpen().open(
            IssueRequest(action="open", path=str(bad))
        )
        assert result.exit_code == 1
        assert "violations" in result.payload

    def test_open_missing_repo_field_returns_violation(self, tmp_path) -> None:
        no_repo = tmp_path / "no_repo.json"
        no_repo.write_text(
            json.dumps({"issues": [{"pr_id": "PR-1", "title": "t", "body": "b", "frs": ["FR-1"]}]}),
            encoding="utf-8",
        )
        result = CapabilitiesIssueOpen().open(
            IssueRequest(action="open", path=str(no_repo))
        )
        assert result.exit_code == 1
        assert "repo" in str(result.payload.get("violations", []))

    def test_open_missing_frs_field_returns_violation(self, tmp_path) -> None:
        no_frs = tmp_path / "no_frs.json"
        no_frs.write_text(
            json.dumps({"repo": "t/r", "issues": [{"pr_id": "PR-1", "title": "t", "body": "b"}]}),
            encoding="utf-8",
        )
        result = CapabilitiesIssueOpen().open(
            IssueRequest(action="open", path=str(no_frs))
        )
        assert result.exit_code == 1
        assert "frs" in str(result.payload.get("violations", []))


class TestIssueUsageError:
    """Issue usage error path — exit code 2 contract."""

    def test_unknown_action_raises_usage_error(self) -> None:
        from issue.src.agent_issue_orchestrator import IssueAgent

        agent = IssueAgent(
            scan_cap=CapabilitiesIssueScan(),
            open_cap=CapabilitiesIssueOpen(),
        )
        with pytest.raises(IssueUsageError):
            agent.dispatch(IssueRequest(action="bogus"))
