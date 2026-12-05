"""Issue open capability (AES capabilities layer).

Implements IIssueOpenProtocol: reads an LLM-written issue.json file,
validates its structure, groups entries by pr_id, and calls
``gh issue create`` per group. One distinct pr_id yields one GitHub
issue; all FRs under that pr_id are aggregated into its body.

No dry-run mode: valid input opens issues immediately; invalid input
is rejected with a structured violation list and exit code 1.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

from issue.src.contract_issue_protocol import IIssueOpenProtocol
from issue.src.taxonomy_issue_request import IssueRequest, IssueResult
from issue.src.utility_issue_helper import gh
from shared.src.taxonomy_sdc_error import GhAuthError, GhRateLimited

# ─── Block 1: Module Declaration ───────────────────────────────────────


class CapabilitiesIssueOpen(IIssueOpenProtocol):
    """Open capability: issue.json → GitHub issues grouped by pr_id."""

    # ─── Block 2: Module Contract ──────────────────────────────────────

    def open(self, request: IssueRequest) -> IssueResult:
        """Validate the issue.json at ``request.path`` and open GitHub issues.

        ``request.path`` is the absolute path to the issue.json file
        (under ``$HOME/develop/<repo>/issue-worker/<run-id>/``).
        """
        file_path = Path(request.path)
        if not file_path.is_file():
            return IssueResult(
                payload={"violations": [f"file not found: {request.path}"]},
                exit_code=1,
                message="issue.json not found",
            )

        try:
            data: dict[str, Any] = json.loads(file_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            return IssueResult(
                payload={"violations": [f"invalid JSON: {exc}"]},
                exit_code=1,
                message="issue.json is not valid JSON",
            )

        violations = _validate_issue_json(data)
        if violations:
            return IssueResult(
                payload={"violations": violations},
                exit_code=1,
                message="issue.json validation failed",
            )

        repo = str(data["repo"])
        issues: list[dict[str, Any]] = data["issues"]

        created: list[dict[str, str]] = []
        for entry in issues:
            pr_id = str(entry["pr_id"])
            title = str(entry["title"])
            body = str(entry["body"])
            frs = entry.get("frs", [])
            fr_count = len(frs) if isinstance(frs, list) else 0

            try:
                issue_url = gh(
                    "issue", "create",
                    "--repo", repo,
                    "--title", title,
                    "--body", body,
                    "--label", "spec-issue",
                )
                created.append({
                    "pr_id": pr_id,
                    "fr_count": str(fr_count),
                    "url": issue_url.strip(),
                })
                print(
                    f"created: {pr_id} ({fr_count} FRs) → {issue_url.strip()}",
                    file=sys.stderr,
                )
            except (GhAuthError, GhRateLimited, RuntimeError) as exc:
                print(f"gh issue create failed for {pr_id}: {exc}", file=sys.stderr)
                created.append({
                    "pr_id": pr_id,
                    "fr_count": str(fr_count),
                    "url": "",
                    "error": str(exc),
                })

        failed = [c for c in created if c.get("error")]
        exit_code = 1 if failed else 0
        return IssueResult(
            payload={"created": created, "failed": len(failed)},
            exit_code=exit_code,
        )

    # ─── Block 3: Module Helpers ───────────────────────────────────────

    def __repr__(self) -> str:
        return "CapabilitiesIssueOpen()"


# ─── Validation ────────────────────────────────────────────────────────


def _validate_issue_json(data: dict[str, Any]) -> list[str]:
    """Return a list of violations; empty list means the file is valid."""
    violations: list[str] = []

    if not isinstance(data, dict):
        return ["top-level value must be a JSON object"]

    repo = data.get("repo")
    if not isinstance(repo, str) or not repo:
        violations.append("missing or empty 'repo' field")

    issues = data.get("issues")
    if not isinstance(issues, list):
        violations.append("missing or non-array 'issues' field")
        return violations

    if not issues:
        violations.append("'issues' array is empty")
        return violations

    for idx, entry in enumerate(issues):
        prefix = f"issues[{idx}]"
        if not isinstance(entry, dict):
            violations.append(f"{prefix}: must be an object")
            continue

        for required in ("pr_id", "title", "body", "frs"):
            if required not in entry:
                violations.append(f"{prefix}: missing '{required}'")

        pr_id = entry.get("pr_id")
        if pr_id is not None and not isinstance(pr_id, str):
            violations.append(f"{prefix}: 'pr_id' must be a string")

        title = entry.get("title")
        if title is not None and not isinstance(title, str):
            violations.append(f"{prefix}: 'title' must be a string")

        body = entry.get("body")
        if body is not None and not isinstance(body, str):
            violations.append(f"{prefix}: 'body' must be a string")

        frs = entry.get("frs")
        if frs is not None:
            if not isinstance(frs, list):
                violations.append(f"{prefix}: 'frs' must be an array")
            elif not frs:
                violations.append(f"{prefix}: 'frs' array is empty")
            else:
                for fr in frs:
                    if not isinstance(fr, str):
                        violations.append(
                            f"{prefix}: frs entries must be strings, got {type(fr).__name__}"
                        )

    return violations


# ─── CLI entry (used by tests and direct runs) ─────────────────────────


def main(argv: list[str] | None = None) -> int:
    """CLI entry for the open step."""
    import argparse

    parser = argparse.ArgumentParser(prog="open.py")
    parser.add_argument("--path", required=True, help="Path to issue.json")
    args = parser.parse_args(argv)

    cap = CapabilitiesIssueOpen()
    result = cap.open(IssueRequest(action="open", path=args.path))
    if result.payload:
        json.dump(result.payload, sys.stdout, indent=2)
        sys.stdout.write("\n")
    return result.exit_code
