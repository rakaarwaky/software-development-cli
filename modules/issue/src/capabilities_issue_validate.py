"""Issue validate capability (AES capabilities layer).

Implements IIssueValidateProtocol: thin wrapper over the shared
``utility_issue_validate`` module (the six post-run invariant checks).

The ledger and report paths are auto-derived from the most recent
per-run artifact directory (``latest_artifact_dir``) when the request
does not pin them, so a fresh ``sdc issue --path <repo> validate``
reads back the last run without any path flags.
"""

from __future__ import annotations

import json
import sys

from issue.src.contract_issue_protocol import IIssueValidateProtocol
from issue.src.taxonomy_issue_request import IssueRequest, IssueResult
from issue.src.utility_issue_helper import latest_artifact_dir
from issue.src.utility_issue_validate import run_checks

# ─── Block 1: Module Declaration ───────────────────────────────────────


class CapabilitiesIssueValidate(IIssueValidateProtocol):
    """Validate capability: post-run invariant checker."""

    # ─── Block 2: Module Contract ──────────────────────────────────────

    def validate(self, request: IssueRequest) -> IssueResult:
        latest = latest_artifact_dir(request.path)
        if latest is None:
            return IssueResult(payload={}, exit_code=1)
        ledger_path = latest / "task-tracker-ledger.jsonl"
        if not ledger_path.is_file():
            return IssueResult(payload={}, exit_code=1)
        report_path = latest / "task-tracker-report.json"
        if not report_path.is_file():
            report_path = None

        result = run_checks(ledger_path, report_path, gh_enabled=False)

        for v in result["violations"]:
            print(
                f"violation [{v['field']}] row {v['row_id']}: {v['message']}",
                file=sys.stderr,
            )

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
    args = parser.parse_args(argv)

    cap = CapabilitiesIssueValidate()
    result = cap.validate(IssueRequest(action="validate", path=args.repo_root or ""))
    return result.exit_code
