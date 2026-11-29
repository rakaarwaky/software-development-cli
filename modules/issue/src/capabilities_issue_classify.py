"""Issue classify capability (AES capabilities layer).

Implements IIssueClassifyProtocol: thin wrapper over the shared ``utility_issue_classify`` utility.
"""

from __future__ import annotations

from shared.src.issue.contract_issue_protocol import IIssueClassifyProtocol
from shared.src.issue.taxonomy_issue_request import IssueRequest, IssueResult
from shared.src.issue.utility_issue_classify import classify_scan

# ─── Block 1: Module Declaration ───────────────────────────────────────


class CapabilitiesIssueClassify(IIssueClassifyProtocol):
    """Classify capability."""

    # ─── Block 2: Module Contract ──────────────────────────────────────

    def classify(self, request: IssueRequest) -> IssueResult:
        import json
        from pathlib import Path
        scan = json.loads(Path(request.scan_out).read_text(encoding="utf-8"))
        classified = classify_scan(
            scan, trust_mode=request.trust_mode, today=request.today or None
        )
        if request.classify_out:
            Path(request.classify_out).write_text(
                json.dumps(classified, indent=2) + "\n", encoding="utf-8"
            )
        elif not request.out:
            print(json.dumps(classified, indent=2))
        return IssueResult(payload=classified, exit_code=0)

    # ─── Block 3: Module Helpers ───────────────────────────────────────

    def __repr__(self) -> str:
        return "CapabilitiesIssueClassify()"
