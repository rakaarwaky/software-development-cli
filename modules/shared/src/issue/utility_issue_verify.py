"""Issue verify capability (AES capabilities layer).

Implements IIssueVerifyProtocol: zero-trust verifier for Done-row claims.
Consumes a ScanOutput JSON document and re-checks every Done row's
``Actual Condition`` evidence against the three proofs the create lane
requires:

1. An exact verification command (a test-runner or gate invocation from
   any supported language: Python, Rust, TypeScript/Node).
2. A pass/fail result for that command.
3. An implementing commit SHA.

A Done row whose evidence is missing any of the three proofs is
reclassified as ``unverified``. A Done row with all three proofs is
confirmed as ``skip`` (ledger only, no issue). Rows that are not Done
pass through with their existing classification untouched.
Folded from the standalone verify.py. Stdlib only.
"""

from __future__ import annotations

import sys
from typing import Any

from shared.src.issue.taxonomy_issue_constant import CMD_RE, RESULT_RE, SHA_RE


def log(msg: str) -> None:
    print(f"[task-tracker:verify] {msg}", file=sys.stderr)


def _row_id(row: dict[str, Any]) -> str:
    return str(row.get("id") or row.get("row_id") or "")


def _row_text(row: dict[str, Any]) -> str:
    """Best available evidence text for a scan row."""
    for key in ("actual_condition", "row_text", "evidence"):
        val = row.get(key)
        if val:
            return str(val)
    return ""


def _check_proofs(text: str) -> dict[str, Any]:
    """Return which of the three proofs are present in ``text``."""
    cmd = CMD_RE.search(text)
    sha = SHA_RE.search(text)
    result = RESULT_RE.search(text)
    return {
        "command": cmd.group(0).strip() if cmd else None,
        "result": result.group(0).strip() if result else None,
        "commit": sha.group(1) if sha else None,
        "complete": bool(cmd and sha and result),
    }


def verify_scan(scan: dict[str, Any]) -> dict[str, Any]:
    """Re-verify every Done row in ``scan`` and return a verdict document.

    The returned document has ``verdicts`` (one entry per Done row with the
    three-proof result), ``confirmed`` (Done rows with all proofs), and
    ``unverified`` (Done rows missing a proof).
    """
    verdicts: list[dict[str, Any]] = []
    confirmed: list[str] = []
    unverified: list[str] = []

    for row in scan.get("rows", []):
        state = str(row.get("state") or "").strip().lower()
        if state != "done":
            continue
        row_id = _row_id(row)
        proofs = _check_proofs(_row_text(row))
        verdict: dict[str, Any] = {
            "row_id": row_id,
            "feature": str(row.get("feature") or "root"),
            "source_doc": str(row.get("source_doc") or ""),
            "proofs": proofs,
            "verdict": "skip" if proofs["complete"] else "unverified",
        }
        verdicts.append(verdict)
        if proofs["complete"]:
            confirmed.append(row_id)
        else:
            unverified.append(row_id)

    return {
        "verdicts": verdicts,
        "confirmed": confirmed,
        "unverified": unverified,
    }


def _apply_to_classified(classified: dict[str, Any], verdict_doc: dict[str, Any]) -> dict[str, Any]:
    """Merge verifier verdicts into a classify.py output document.

    Done rows confirmed by the verifier become ``skip``; Done rows that fail
    verification become ``unverified``. Non-Done rows are untouched.
    """
    by_row = {v["row_id"]: v for v in verdict_doc["verdicts"]}
    for row in classified.get("rows", []):
        row_id = str(row.get("row_id") or "")
        verdict = by_row.get(row_id)
        if verdict is None:
            continue
        row["classification"] = verdict["verdict"]
        row["proof"] = verdict["proofs"]
    return classified
