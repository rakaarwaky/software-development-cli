"""Tests for the issue run capability (dry-run mode only; no network).

Uses the repo-local import shim so pytest (run from the repo root) can
import the run capability.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from issue.src import utility_issue_ledger as ledger
from issue.src import utility_issue_scan as scan
from issue.src.utility_issue_helper import GhAuthError, GhRateLimited

from modules.issue.src import capabilities_issue_run as run

REPO_ROOT = Path(__file__).resolve().parent / "fixtures" / "sample_repo"


def _discovery(tmp_path: Path) -> Path:
    """Write discovery JSON to a temp path and return it."""
    disc = tmp_path / "test-discovery.json"
    disc.write_text(
        json.dumps(
            {
                "root": ["ROADMAP.md"],
                "features": [
                    {
                        "name": "modules/featurename",
                        "dir": "modules/featurename",
                        "docs": ["modules/featurename/BACKLOG.md"],
                    },
                    {
                        "name": "modules/surfacename",
                        "dir": "modules/surfacename",
                        "docs": ["modules/surfacename/BACKLOG.md"],
                    },
                    {
                        "name": "modules/shared",
                        "dir": "modules/shared",
                        "docs": ["modules/shared/BACKLOG.md"],
                    },
                    {
                        "name": "packages/featurename",
                        "dir": "packages/featurename",
                        "docs": ["packages/featurename/BACKLOG.md"],
                    },
                    {
                        "name": "packages/surfacename",
                        "dir": "packages/surfacename",
                        "docs": ["packages/surfacename/BACKLOG.md"],
                    },
                    {
                        "name": "packages/shared",
                        "dir": "packages/shared",
                        "docs": ["packages/shared/BACKLOG.md"],
                    },
                    {
                        "name": "crates/featurename",
                        "dir": "crates/featurename",
                        "docs": ["crates/featurename/BACKLOG.md"],
                    },
                    {
                        "name": "crates/surfacename",
                        "dir": "crates/surfacename",
                        "docs": ["crates/surfacename/BACKLOG.md"],
                    },
                    {
                        "name": "crates/shared",
                        "dir": "crates/shared",
                        "docs": ["crates/shared/BACKLOG.md"],
                    },
                ],
            }
        ),
        encoding="utf-8",
    )
    return disc


def _run_dry_run(tmp_path: Path, monkeypatch: Any) -> dict[str, Any]:
    report = tmp_path / "report.json"
    disc = _discovery(tmp_path)
    # Set XDG_DATA_HOME to isolate cache in tests
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "xdg"))
    code = run.run(
        str(REPO_ROOT),
        str(disc),
        str(tmp_path / "scan.json"),
        str(tmp_path / "classified.json"),
        "no-trust",
        True,
        str(tmp_path / "ledger.jsonl"),
        str(report),
    )
    return {"code": code, "report": report}


def test_run_dry_run_exits_zero_and_writes_report_only(
    tmp_path: Path, monkeypatch: Any
) -> None:
    result = _run_dry_run(tmp_path, monkeypatch)
    assert result["code"] == 0
    assert result["report"].is_file()
    report = json.loads(result["report"].read_text(encoding="utf-8"))
    assert report["rows_scanned"] == 14
    assert "closing_conditions" in report
    assert "pending_infra" in report
    assert "invariant_ok" in report
    # Dry-run does not write a ledger; ledger path may or may not exist.


def test_run_dry_run_report_phase_fields(tmp_path: Path, monkeypatch: Any) -> None:
    result = _run_dry_run(tmp_path, monkeypatch)
    report = json.loads(result["report"].read_text(encoding="utf-8"))
    for field in (
        "rows_scanned",
        "incomplete",
        "doc_sync",
        "unverified",
        "fr_orphan",
        "skipped",
        "created",
        "commented",
        "rollup_mismatches",
        "closing_conditions",
        "actionable_verdict_count",
        "pending_infra",
        "invariant_ok",
    ):
        assert field in report, f"missing {field}"
    # Dry-run creates/comments nothing yet.
    assert report["created"] == 0
    assert report["commented"] == 0


def test_run_main_cwd_and_trust_mode(tmp_path: Path, monkeypatch: Any) -> None:
    repo = tmp_path / "sample_repo"
    import shutil

    shutil.copytree(REPO_ROOT, repo)
    # Write discovery.json at the repo root (run.py falls back to it).
    repo.joinpath("discovery.json").write_text(
        json.dumps(
            {
                "root": ["ROADMAP.md"],
                "features": [
                    {
                        "name": "modules/featurename",
                        "dir": "modules/featurename",
                        "docs": ["modules/featurename/BACKLOG.md"],
                    },
                    {
                        "name": "modules/surfacename",
                        "dir": "modules/surfacename",
                        "docs": ["modules/surfacename/BACKLOG.md"],
                    },
                    {
                        "name": "modules/shared",
                        "dir": "modules/shared",
                        "docs": ["modules/shared/BACKLOG.md"],
                    },
                    {
                        "name": "packages/featurename",
                        "dir": "packages/featurename",
                        "docs": ["packages/featurename/BACKLOG.md"],
                    },
                    {
                        "name": "packages/surfacename",
                        "dir": "packages/surfacename",
                        "docs": ["packages/surfacename/BACKLOG.md"],
                    },
                    {
                        "name": "packages/shared",
                        "dir": "packages/shared",
                        "docs": ["packages/shared/BACKLOG.md"],
                    },
                    {
                        "name": "crates/featurename",
                        "dir": "crates/featurename",
                        "docs": ["crates/featurename/BACKLOG.md"],
                    },
                    {
                        "name": "crates/surfacename",
                        "dir": "crates/surfacename",
                        "docs": ["crates/surfacename/BACKLOG.md"],
                    },
                    {
                        "name": "crates/shared",
                        "dir": "crates/shared",
                        "docs": ["crates/shared/BACKLOG.md"],
                    },
                ],
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.chdir(repo)
    fake_home = tmp_path / "home"
    monkeypatch.setattr(Path, "home", lambda: fake_home)

    code = run.main(["trust", "--dry-run"])
    assert code == 0


def test_run_live_success_path_monkeypatched(tmp_path: Path, monkeypatch: Any) -> None:
    disc = _discovery(tmp_path)
    report = tmp_path / "report.json"
    ledger_p = tmp_path / "ledger.jsonl"
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "xdg"))

    created_issues: list[tuple[int, str, str, list[str]]] = []

    def fake_gh_issue_create(title: str, body: str, labels: list[str]) -> int | None:
        num = len(created_issues) + 100
        created_issues.append((num, title, body, labels))
        return num

    monkeypatch.setattr(run, "_gh_issue_create", fake_gh_issue_create)
    monkeypatch.setattr(run, "_ensure_labels", lambda labels: None)

    code = run.run(
        str(REPO_ROOT),
        str(disc),
        str(tmp_path / "scan.json"),
        str(tmp_path / "classified.json"),
        "no-trust",
        False,
        str(ledger_p),
        str(report),
    )
    assert code == 0
    assert ledger_p.is_file()
    assert report.is_file()
    assert len(created_issues) > 0

    rep_data = json.loads(report.read_text(encoding="utf-8"))
    assert rep_data["created"] == len(created_issues)
    assert rep_data["commented"] == 0
    assert rep_data["invariant_ok"] is True
    assert rep_data["pending_infra"] == []

    # Granular ledger assertions
    entries = ledger.read_ledger(ledger_p)
    assert len(entries) >= len(created_issues)
    for entry in entries:
        assert entry["id"] != []
        assert entry["class_"] in ledger.CLASS_VOCABULARY
        if entry["action"] == "created":
            assert entry["issue"] in [c[0] for c in created_issues]
            assert entry["closing_condition"] != "—"
            assert entry["closing_condition"] != ""

    # Granular issue payload assertions
    for num, title, body, labels in created_issues:
        assert title.startswith("[")
        assert "unknown" not in title
        assert "spec-issue" in labels
        assert len(labels) == 2
        assert "## Rows" in body
        assert "## Closing conditions" in body


def test_run_live_gh_create_failure_handling(tmp_path: Path, monkeypatch: Any) -> None:
    disc = _discovery(tmp_path)
    report = tmp_path / "report.json"
    ledger_p = tmp_path / "ledger.jsonl"
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "xdg"))

    def fail_gh_issue_create(title: str, body: str, labels: list[str]) -> int | None:
        return None

    monkeypatch.setattr(run, "_gh_issue_create", fail_gh_issue_create)
    # Mock _ensure_labels to do nothing
    monkeypatch.setattr(run, "_ensure_labels", lambda labels: None)

    code = run.run(
        str(REPO_ROOT),
        str(disc),
        str(tmp_path / "scan.json"),
        str(tmp_path / "classified.json"),
        "no-trust",
        False,
        str(ledger_p),
        str(report),
    )
    assert code == 1
    # Verify no issue:0 ledger entries on failure
    if ledger_p.is_file():
        entries = ledger.read_ledger(ledger_p)
        assert all(e["issue"] != 0 for e in entries), "no zero-issue entries on failure"


def test_run_live_validation_failure_exits_one(
    tmp_path: Path, monkeypatch: Any
) -> None:
    disc = _discovery(tmp_path)
    report = tmp_path / "report.json"
    ledger_p = tmp_path / "ledger.jsonl"
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "xdg"))

    monkeypatch.setattr(run, "_gh_issue_create", lambda t, b, l: 101)
    monkeypatch.setattr(run, "_ensure_labels", lambda labels: None)
    monkeypatch.setattr(
        run,
        "_run_validate",
        lambda repo, lpath, rpath: {
            "violations": [{"field": "test", "row_id": "r1", "message": "fail"}]
        },
    )

    code = run.run(
        str(REPO_ROOT),
        str(disc),
        str(tmp_path / "scan.json"),
        str(tmp_path / "classified.json"),
        "no-trust",
        False,
        str(ledger_p),
        str(report),
    )
    assert code == 1
    # Verify no issue:0 ledger entries on validation failure
    if ledger_p.is_file():
        entries = ledger.read_ledger(ledger_p)
        assert all(e["issue"] != 0 for e in entries), (
            "no zero-issue entries on validation failure"
        )


def test_run_live_step_3_5_exception_handling(tmp_path: Path, monkeypatch: Any) -> None:
    disc = _discovery(tmp_path)
    report = tmp_path / "report.json"
    ledger_p = tmp_path / "ledger.jsonl"
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "xdg"))

    def raise_rate_limit(title: str, body: str, labels: list[str]) -> int | None:
        raise GhRateLimited("rate limit hit")

    monkeypatch.setattr(run, "_gh_issue_create", raise_rate_limit)
    monkeypatch.setattr(run, "_ensure_labels", lambda labels: None)

    code = run.run(
        str(REPO_ROOT),
        str(disc),
        str(tmp_path / "scan.json"),
        str(tmp_path / "classified.json"),
        "no-trust",
        False,
        str(ledger_p),
        str(report),
    )
    assert code == 1
    # Verify no issue:0 ledger entries on exception
    if ledger_p.is_file():
        entries = ledger.read_ledger(ledger_p)
        assert all(e["issue"] != 0 for e in entries), (
            "no zero-issue entries on exception"
        )


def test_run_live_gh_auth_error_handling(tmp_path: Path, monkeypatch: Any) -> None:
    disc = _discovery(tmp_path)
    report = tmp_path / "report.json"
    ledger_p = tmp_path / "ledger.jsonl"
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "xdg"))

    def raise_auth_error(title: str, body: str, labels: list[str]) -> int | None:
        raise GhAuthError("authentication required")

    monkeypatch.setattr(run, "_gh_issue_create", raise_auth_error)
    monkeypatch.setattr(run, "_ensure_labels", lambda labels: None)

    code = run.run(
        str(REPO_ROOT),
        str(disc),
        str(tmp_path / "scan.json"),
        str(tmp_path / "classified.json"),
        "no-trust",
        False,
        str(ledger_p),
        str(report),
    )
    assert code == 1
    # Verify no issue:0 ledger entries on auth error
    if ledger_p.is_file():
        entries = ledger.read_ledger(ledger_p)
        assert all(e["issue"] != 0 for e in entries), (
            "no zero-issue entries on auth error"
        )


def test_run_caching_behavior(tmp_path: Path, monkeypatch: Any) -> None:
    repo = tmp_path / "sample_repo"
    import shutil

    shutil.copytree(REPO_ROOT, repo)
    disc = _discovery(tmp_path)
    scan_json = tmp_path / "scan.json"
    class_json = tmp_path / "classified.json"
    report = tmp_path / "report.json"
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "xdg"))

    code1 = run.run(
        str(repo),
        str(disc),
        str(scan_json),
        str(class_json),
        "no-trust",
        True,
        report_path=str(report),
    )
    assert code1 == 0
    assert scan_json.is_file()

    scan_calls = []
    original_run_scan = scan.run_scan

    def spy_run_scan(*args: Any, **kwargs: Any) -> Any:
        scan_calls.append(args)
        return original_run_scan(*args, **kwargs)

    monkeypatch.setattr(scan, "run_scan", spy_run_scan)

    code2 = run.run(
        str(repo),
        str(disc),
        str(scan_json),
        str(class_json),
        "no-trust",
        True,
        report_path=str(report),
    )
    assert code2 == 0
    assert len(scan_calls) == 0

    mod_doc = repo / "modules" / "featurename" / "BACKLOG.md"
    mod_doc.write_text(
        mod_doc.read_text(encoding="utf-8") + "\n<!-- edit -->\n",
        encoding="utf-8",
    )

    code3 = run.run(
        str(repo),
        str(disc),
        str(scan_json),
        str(class_json),
        "no-trust",
        True,
        report_path=str(report),
    )
    assert code3 == 0
    assert len(scan_calls) == 1


def test_ledger_invariants_orphan_and_rollup_classes() -> None:
    """Loop over ds_orphan, dt_orphan, pr_orphan, rollup_mismatch for issue and closing_condition checks."""
    test_cases = [
        (
            "ds_orphan",
            "DS-01",
            "modules/BACKLOG.md",
            "modules",
            "Reconcile DS-01 in BACKLOG.md: set row DS-01 to Done",
            10,
        ),
        (
            "dt_orphan",
            "DT-01",
            "modules/BACKLOG.md",
            "modules",
            "Reconcile DT-01 in BACKLOG.md: set row DT-01 to Done",
            11,
        ),
        (
            "pr_orphan",
            "PR-01",
            "ROADMAP.md",
            "root",
            "Reconcile PR-01 in ROADMAP.md: set row PR-01 to Done",
            12,
        ),
        (
            "rollup_mismatch",
            "feat",
            "ROADMAP.md",
            "feat",
            "Reconcile feat/src/ state with roll-up claim; gate: python3 -m pytest feat/tests -q passes",
            13,
        ),
    ]

    for cls, row_id, doc, feature, closing_cond, issue_num in test_cases:
        entry = {
            "run": "2026-11-22",
            "row": row_id,
            "doc": doc,
            "feature": feature,
            "fr": [],
            "id": [row_id],
            "state": "Ready",
            "priority": "P1",
            "class": cls,
            "proof": {"verdict": cls, "evidence": cls},
            "closing_condition": closing_cond,
            "issue": issue_num,
            "action": "created",
        }
        parsed = ledger.parse_line(json.dumps(entry))
        violations = ledger.verify_ledger_invariants([parsed])
        assert violations == [], f"Unexpected violations for {cls}: {violations}"

        # Test missing issue
        no_issue = dict(parsed)
        no_issue["issue"] = 0
        v_no_issue = ledger.verify_ledger_invariants([no_issue])
        assert any(v.field == "issue" for v in v_no_issue), (
            f"Expected issue violation for {cls}"
        )

        # Test bad closing condition
        bad_cc = dict(parsed)
        if cls == "rollup_mismatch":
            bad_cc["closing_condition"] = "no src path or test command"
        else:
            bad_cc["closing_condition"] = "just prose without doc or row"
        v_bad_cc = ledger.verify_ledger_invariants([bad_cc])
        assert any(v.field == "closing_condition" for v in v_bad_cc), (
            f"Expected closing_condition violation for {cls}"
        )
