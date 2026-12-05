"""Issue verify capability (AES capabilities layer).

Implements IIssueVerifyProtocol: thin wrapper over the shared
``utility_issue_verify`` utility. Internal pipeline step — ``run`` folds
it in (no-trust mode only); it re-checks the scan rows ``run`` just
produced against the three proofs a Done row requires.
"""

from __future__ import annotations

from pathlib import Path

from issue.src.contract_issue_protocol import IIssueVerifyProtocol
from issue.src.taxonomy_issue_request import IssueRequest, IssueResult
from issue.src.utility_issue_helper import (
    SCAN_OUT_NAME,
    issue_worker_base,
    resolve_issue_context,
)
from issue.src.utility_issue_verify import verify_scan

# ─── Block 1: Module Declaration ───────────────────────────────────────


class CapabilitiesIssueVerify(IIssueVerifyProtocol):
    """Verify capability."""

    # ─── Block 2: Module Contract ──────────────────────────────────────

    def verify(self, request: IssueRequest) -> IssueResult:
        import json

        from issue.src.utility_issue_verify import log

        ctx = resolve_issue_context(request.path)
        # When called standalone (not folded into run), the scan_out in
        # the fresh run dir does not exist yet; fall back to the most
        # recent run's scan artifact that actually has a scan_out file.
        scan_path = ctx.scan_out if ctx.scan_out.is_file() else _find_latest_scan_out(ctx.repo_root)
        if scan_path is not None and scan_path.is_file():
            scan = json.loads(scan_path.read_text(encoding="utf-8"))
        else:
            scan = {}
        verdict_doc = verify_scan(scan)
        log(
            f"{len(verdict_doc['verdicts'])} Done row(s) checked: "
            f"{len(verdict_doc['confirmed'])} confirmed, "
            f"{len(verdict_doc['unverified'])} unverified"
        )
        return IssueResult(payload=verdict_doc, exit_code=0)

    # ─── Block 3: Module Helpers ───────────────────────────────────────

    def __repr__(self) -> str:
        return "CapabilitiesIssueVerify()"


def _find_latest_scan_out(repo_root: str | Path) -> Path | None:
    """Find the most recent scan_out across all run dirs under the repo's issue-worker base.

    Unlike ``latest_artifact_dir`` (which returns the newest run dir even
    if empty), this specifically looks for a run dir that contains a
    ``task-tracker-scan.json`` file, so internal steps (classify/verify)
    can fall back to a prior run's scan artifact when the fresh run dir
    has not written one yet.
    """
    base = issue_worker_base(repo_root)
    candidates: list[Path] = []
    for d in base.iterdir():
        if not (d.is_dir() and len(d.name) == 8 and d.name == d.name.lower()):
            continue
        scan_path = d / SCAN_OUT_NAME
        if scan_path.is_file():
            candidates.append(scan_path)
    if not candidates:
        return None
    return max(candidates, key=lambda p: p.stat().st_mtime)


def main(argv: list[str] | None = None) -> int:
    """CLI entry for the verify step (used by tests and direct runs)."""
    import argparse

    parser = argparse.ArgumentParser(prog="verify.py")
    parser.add_argument("--repo-root", default=None)
    args = parser.parse_args(argv)

    cap = CapabilitiesIssueVerify()
    result = cap.verify(IssueRequest(action="verify", path=args.repo_root or ""))
    return result.exit_code
