"""Issue verify capability (AES capabilities layer).

Implements IIssueVerifyProtocol: thin wrapper over the shared ``utility_issue_verify`` utility.
"""

from __future__ import annotations

from shared.src.issue.contract_issue_protocol import IIssueVerifyProtocol
from shared.src.issue.taxonomy_issue_request import IssueRequest, IssueResult
from shared.src.issue.utility_issue_verify import verify_scan

# ─── Block 1: Module Declaration ───────────────────────────────────────


class CapabilitiesIssueVerify(IIssueVerifyProtocol):
    """Verify capability."""

    # ─── Block 2: Module Contract ──────────────────────────────────────

    def verify(self, request: IssueRequest) -> IssueResult:
        import json
        import sys
        from pathlib import Path
        scan_path = Path(request.scan_out)
        if not scan_path.is_file():
            from shared.src.issue.utility_issue_verify import log
            log(f"scan output not found: {scan_path}")
            return IssueResult(payload={}, exit_code=1)
        try:
            scan = json.loads(scan_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            from shared.src.issue.utility_issue_verify import log
            log(f"invalid scan JSON: {exc}")
            return IssueResult(payload={}, exit_code=1)
        verdict_doc = verify_scan(scan)
        from shared.src.issue.utility_issue_verify import log
        log(
            f"{len(verdict_doc['verdicts'])} Done row(s) checked: "
            f"{len(verdict_doc['confirmed'])} confirmed, "
            f"{len(verdict_doc['unverified'])} unverified"
        )
        output = verdict_doc
        if request.classify_out:
            classify_path = Path(request.classify_out)
            if not classify_path.is_file():
                log(f"classify output not found: {classify_path}")
                return IssueResult(payload={}, exit_code=1)
            try:
                classified = json.loads(classify_path.read_text(encoding="utf-8"))
            except json.JSONDecodeError as exc:
                log(f"invalid classify JSON: {exc}")
                return IssueResult(payload={}, exit_code=1)
            from shared.src.issue.utility_issue_verify import _apply_to_classified
            output = _apply_to_classified(classified, verdict_doc)
        text = json.dumps(output, indent=2) + "\n"
        if request.out:
            Path(request.out).write_text(text, encoding="utf-8")
        else:
            sys.stdout.write(text)
        return IssueResult(payload=output, exit_code=0)

    # ─── Block 3: Module Helpers ───────────────────────────────────────

    def __repr__(self) -> str:
        return "CapabilitiesIssueVerify()"
