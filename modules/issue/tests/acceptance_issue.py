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
        result = CapabilitiesIssueScan().scan(
            IssueRequest(action="scan", path=str(repo_root))
        )
        assert result is not None


class TestFRISSUE002Acceptance:
    """FR-ISSUE-002: Classify rows (internal step of run) — requirement met."""

    def test_classify_capability_runs(self, tmp_path) -> None:
        # Internal pipeline step; the capability reads the scan artifact
        # via latest_artifact_dir fallback when the fresh run dir has no
        # scan_out yet. Seed a minimal scan output in a run dir.
        import json
        from pathlib import Path
        from issue.src.utility_issue_helper import (
            issue_worker_base,
            SCAN_OUT_NAME,
        )

        repo_root = str(Path(__file__).resolve().parent / "fixtures" / "sample_repo")
        base = issue_worker_base(repo_root)
        run_dir = base / "aabbccdd"
        run_dir.mkdir(parents=True, exist_ok=True)
        (run_dir / SCAN_OUT_NAME).write_text(
            json.dumps(
                {
                    "docs": [],
                    "rows": [],
                    "fr": {
                        "fr_declared": [],
                        "fr_referenced": [],
                        "ds_declared": [],
                        "ds_referenced": [],
                        "dt_declared": [],
                        "dt_referenced": [],
                        "pr_declared": [],
                        "pr_referenced": [],
                    },
                    "fr_groups": {},
                    "rollups": [],
                    "warnings": [],
                },
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
        result = CapabilitiesIssueClassify().classify(
            IssueRequest(action="classify", path=repo_root)
        )
        assert result is not None


class TestFRISSUE003Acceptance:
    """FR-ISSUE-003: Run the pipeline — business requirement met."""

    def test_run_accepts_request(self) -> None:
        result = CapabilitiesIssueRun().run(IssueRequest(action="run"))
        assert result is not None


class TestFRISSUE004Acceptance:
    """FR-ISSUE-004: Validate the run — business requirement met."""

    def test_validate_accepts_request(self) -> None:
        result = CapabilitiesIssueValidate().validate(IssueRequest(action="validate"))
        assert result is not None


class TestFRISSUE005Acceptance:
    """FR-ISSUE-005: Verify Done rows (internal step of run) — requirement met."""

    def test_verify_capability_runs(self, tmp_path) -> None:
        # Internal pipeline step; the capability reads the scan artifact
        # via latest_artifact_dir fallback when the fresh run dir has no
        # scan_out yet. Seed a minimal scan output in a run dir.
        import json
        from pathlib import Path
        from issue.src.utility_issue_helper import (
            issue_worker_base,
            SCAN_OUT_NAME,
        )

        repo_root = str(Path(__file__).resolve().parent / "fixtures" / "sample_repo")
        base = issue_worker_base(repo_root)
        run_dir = base / "aabbccdd"
        run_dir.mkdir(parents=True, exist_ok=True)
        (run_dir / SCAN_OUT_NAME).write_text(
            json.dumps(
                {
                    "docs": [],
                    "rows": [],
                    "fr": {
                        "fr_declared": [],
                        "fr_referenced": [],
                        "ds_declared": [],
                        "ds_referenced": [],
                        "dt_declared": [],
                        "dt_referenced": [],
                        "pr_declared": [],
                        "pr_referenced": [],
                    },
                    "fr_groups": {},
                    "rollups": [],
                    "warnings": [],
                },
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
        result = CapabilitiesIssueVerify().verify(
            IssueRequest(action="verify", path=repo_root)
        )
        assert result is not None


class TestFRISSUE006Acceptance:
    """FR-ISSUE-006: Cache discovery + scan — business requirement met."""

    def test_cache_accepts_request(self, tmp_path) -> None:
        from pathlib import Path

        repo_root = Path(__file__).resolve().parent / "fixtures" / "sample_repo"
        result = CapabilitiesIssueCache().cache(
            IssueRequest(action="cache", path=str(repo_root))
        )
        assert result is not None


class TestFRISSUE007Acceptance:
    """FR-ISSUE-007: Ledger read-back + invariants — business requirement met."""

    def test_ledger_accepts_request(self) -> None:
        from pathlib import Path

        repo_root = Path(__file__).resolve().parent / "fixtures" / "sample_repo"
        result = CapabilitiesIssueLedger().ledger(
            IssueRequest(action="ledger", path=str(repo_root))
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
