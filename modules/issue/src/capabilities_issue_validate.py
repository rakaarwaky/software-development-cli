"""Issue validate capability (AES capabilities layer).

Implements IIssueValidateProtocol: thin wrapper over the shared
``utility_issue_validate`` module (the six post-run invariant checks).
"""

from __future__ import annotations

import json
from pathlib import Path

from issue.src.contract_issue_protocol import IIssueValidateProtocol
from issue.src.taxonomy_issue_request import IssueRequest, IssueResult
from issue.src.utility_issue_helper import GhAuthError, artifact_dir
from issue.src.utility_issue_validate import log, run_checks

# ─── Block 1: Module Declaration ───────────────────────────────────────


class CapabilitiesIssueValidate(IIssueValidateProtocol):
    """Validate capability: post-run invariant checker."""

    # ─── Block 2: Module Contract ──────────────────────────────────────

    def validate(self, request: IssueRequest) -> IssueResult:
        repo_root = request.repo_root or str(Path.cwd())
        art_dir = artifact_dir(repo_root)
        ledger_path = (
            Path(request.ledger)
            if request.ledger
            else art_dir / "task-tracker-ledger.jsonl"
        )
        if not ledger_path.is_file():
            log(f"ledger not found: {ledger_path}")
            return IssueResult(payload={}, exit_code=1)
        report_path = (
            Path(request.report)
            if request.report
            else (
                art_dir / "task-tracker-report.json"
                if (art_dir / "task-tracker-report.json").is_file()
                else None
            )
        )
        if report_path is not None and not report_path.is_file():
            log(f"run report not found: {report_path}")
            report_path = None

        try:
            result = run_checks(ledger_path, report_path, gh_enabled=request.gh)
        except GhAuthError as exc:
            log(f"GH_AUTH_REQUIRED: {exc}")
            return IssueResult(payload={}, exit_code=1)

        log(f"checks: {result['summary']}")
        for v in result["violations"]:
            log(f"violation [{v['field']}] row {v['row_id']}: {v['message']}")

        if request.out:
            with open(request.out, "w", encoding="utf-8") as fh:
                json.dump(result, fh, indent=2)
                fh.write("\n")
        else:
            print(json.dumps(result, indent=2))

        return IssueResult(payload=result, exit_code=int(result["exit_code"]))

    # ─── Block 3: Module Helpers ───────────────────────────────────────

    def __repr__(self) -> str:
        return "CapabilitiesIssueValidate()"


def main(argv: list[str] | None = None) -> int:
    """CLI entry for the validate step (used by tests and direct runs)."""
    import argparse

    parser = argparse.ArgumentParser(prog="validate.py")
    parser.add_argument(
        "--repo-root",
        default=None,
        help="Absolute path to the AES repo (defaults to cwd).",
    )
    parser.add_argument(
        "--ledger", default=None, help="Path to the task-tracker ledger JSONL."
    )
    parser.add_argument("--report", default=None, help="Run-report JSON artifact.")
    parser.add_argument(
        "--gh", action="store_true", help="Enable the network liveness check."
    )
    parser.add_argument(
        "--out", default=None, help="Write the validate report JSON here."
    )
    args = parser.parse_args(argv)

    cap = CapabilitiesIssueValidate()
    result = cap.validate(
        IssueRequest(
            action="validate",
            repo_root=args.repo_root or "",
            ledger=args.ledger or "",
            report=args.report or "",
            gh=args.gh,
            out=args.out or "",
        )
    )
    return result.exit_code
