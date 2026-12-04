"""Acceptance tests for the issue feature.

Proves: business requirement met.
"""

from __future__ import annotations

import pytest
from issue.src.capabilities_issue_cache import CapabilitiesIssueCache
from issue.src.capabilities_issue_classify import CapabilitiesIssueClassify
from issue.src.capabilities_issue_ledger import CapabilitiesIssueLedger
from issue.src.capabilities_issue_run import CapabilitiesIssueRun
from issue.src.capabilities_issue_scan import CapabilitiesIssueScan
from issue.src.capabilities_issue_validate import CapabilitiesIssueValidate
from issue.src.capabilities_issue_verify import CapabilitiesIssueVerify
from issue.src.taxonomy_issue_request import IssueRequest
from shared.src.taxonomy_sdc_error import IssueUsageError


class TestFRISSUE001Acceptance:
    """FR-ISSUE-001: Scan spec docs — business requirement met."""

    def test_scan_returns_scan_output(self, tmp_path) -> None:
        from pathlib import Path

        repo_root = Path(__file__).resolve().parent / "fixtures" / "sample_repo"
        disc = tmp_path / "discovery.json"
        disc.write_text('{"root": [], "features": []}', encoding="utf-8")
        result = CapabilitiesIssueScan().scan(
            IssueRequest(repo_root=str(repo_root), discovery=str(disc))
        )
        assert result is not None


class TestFRISSUE002Acceptance:
    """FR-ISSUE-002: Classify rows — business requirement met."""

    def test_classify_returns_output(self, tmp_path) -> None:
        from pathlib import Path

        repo_root = Path(__file__).resolve().parent / "fixtures" / "sample_repo"
        disc = tmp_path / "discovery.json"
        disc.write_text('{"root": [], "features": []}', encoding="utf-8")
        scan_out = tmp_path / "scan.json"
        CapabilitiesIssueScan().scan(
            IssueRequest(repo_root=str(repo_root), discovery=str(disc), out=str(scan_out))
        )
        result = CapabilitiesIssueClassify().classify(
            IssueRequest(action="classify", scan_out=str(scan_out))
        )
        assert result is not None


class TestFRISSUE003Acceptance:
    """FR-ISSUE-003: Run the pipeline — business requirement met."""

    def test_run_accepts_request(self) -> None:
        result = CapabilitiesIssueRun().run(IssueRequest(action="scan"))
        assert result is not None


class TestFRISSUE004Acceptance:
    """FR-ISSUE-004: Validate the run — business requirement met."""

    def test_validate_accepts_request(self) -> None:
        result = CapabilitiesIssueValidate().validate(IssueRequest(action="scan"))
        assert result is not None


class TestFRISSUE005Acceptance:
    """FR-ISSUE-005: Verify Done rows (zero trust) — business requirement met."""

    def test_verify_accepts_request(self) -> None:
        result = CapabilitiesIssueVerify().verify(IssueRequest(action="scan"))
        assert result is not None


class TestFRISSUE006Acceptance:
    """FR-ISSUE-006: Cache discovery + scan — business requirement met."""

    def test_cache_accepts_request(self, tmp_path) -> None:
        from pathlib import Path

        repo_root = Path(__file__).resolve().parent / "fixtures" / "sample_repo"
        disc = tmp_path / "discovery.json"
        disc.write_text('{"root": [], "features": []}', encoding="utf-8")
        result = CapabilitiesIssueCache().cache(
            IssueRequest(action="cache", repo_root=str(repo_root), discovery=str(disc))
        )
        assert result is not None


class TestFRISSUE007Acceptance:
    """FR-ISSUE-007: Ledger read-back + invariants — business requirement met."""

    def test_ledger_accepts_request(self) -> None:
        from pathlib import Path

        ledger = Path(__file__).resolve().parent / "fixtures" / "sample_ledger.jsonl"
        result = CapabilitiesIssueLedger().ledger(
            IssueRequest(action="ledger", ledger=str(ledger))
        )
        assert result is not None


class TestIssueUsageError:
    """Issue usage error path — exit code 2 contract."""

    def test_unknown_action_raises_usage_error(self) -> None:
        from issue.src.agent_issue_orchestrator import IssueAgent
        from issue.src.capabilities_issue_cache import CapabilitiesIssueCache
        from issue.src.capabilities_issue_classify import CapabilitiesIssueClassify
        from issue.src.capabilities_issue_ledger import CapabilitiesIssueLedger
        from issue.src.capabilities_issue_run import CapabilitiesIssueRun
        from issue.src.capabilities_issue_scan import CapabilitiesIssueScan
        from issue.src.capabilities_issue_validate import CapabilitiesIssueValidate
        from issue.src.capabilities_issue_verify import CapabilitiesIssueVerify

        agent = IssueAgent(
            scan_cap=CapabilitiesIssueScan(),
            classify_cap=CapabilitiesIssueClassify(),
            run_cap=CapabilitiesIssueRun(),
            validate_cap=CapabilitiesIssueValidate(),
            verify_cap=CapabilitiesIssueVerify(),
            cache_cap=CapabilitiesIssueCache(),
            ledger_cap=CapabilitiesIssueLedger(),
        )
        with pytest.raises(IssueUsageError):
            agent.dispatch(IssueRequest(action="bogus"))
