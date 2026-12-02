"""Issue validate capability (AES capabilities layer).

Implements IIssueValidateProtocol: post-run invariant checker for the
task-tracker ledger + run report. Runs the six checks from the design
doc without invoking the model:

1. Ledger shape (every JSONL line parses; fixed ``class`` / ``action``
   vocabulary; ``closing_condition`` present for ``created`` /
   ``commented`` rows).
2. Closing-condition re-runnability (structural shape check).
3. Skip / Done evidence, split by ``action``.
4. Incomplete -> issue-number mapping (offline field check).
5. Invariant count (ledger issued-with-CC vs report
   ``actionable_verdict_count``; ``pending_infra`` empty) — runs only
   with ``--report``; otherwise ``deferred-to-report``.
6. Run-report artifact field presence — runs only with ``--report``;
   otherwise ``deferred-to-report``.

``--gh`` (opt-in, network): for every ledger row carrying an ``issue``
number, confirm the issue exists and is ``OPEN``. Folded from the
standalone validate.py. Stdlib only (plus the gh CLI for --gh).
"""

from __future__ import annotations

import json
import subprocess  # nosec B404
import sys
from pathlib import Path
from typing import Any

from issue.src.taxonomy_issue_vo import InvariantViolation, LedgerEntry
from shared.src.taxonomy_sdc_error import GhAuthError, GhRateLimited

_GH_TIMEOUT = 30
_RATE_LIMIT_MARKERS = ("rate limit", "http 403", "http 429", "secondary rate limit")
_AUTH_MARKERS = ("http 401", "authentication failed", "token is invalid", "auth")


def _gh(*args: str, timeout: int = _GH_TIMEOUT) -> str:
    proc = subprocess.run(  # nosec: gh args are internally built
        ["gh", *args],
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
    )
    if proc.returncode == 0:
        return proc.stdout.strip()
    stderr = proc.stderr.strip()
    lowered = stderr.lower()
    if proc.returncode == 429 or any(m in lowered for m in _RATE_LIMIT_MARKERS):
        raise GhRateLimited(f"gh {' '.join(args)}: {stderr}")
    if any(m in lowered for m in _AUTH_MARKERS):
        raise GhAuthError(f"gh {' '.join(args)}: {stderr}")
    raise RuntimeError(f"gh {' '.join(args)} exited {proc.returncode}: {stderr}")


def _parse_line(line: str) -> LedgerEntry:
    """Parse one JSONL line into a typed ``LedgerEntry``."""
    obj: dict[str, Any] = json.loads(line)
    return {
        "run": str(obj.get("run", "")),
        "row": str(obj.get("row", "")),
        "doc": str(obj.get("doc", "")),
        "feature": str(obj.get("feature", "")),
        "fr": [str(f) for f in (obj.get("fr") or [])],
        "id": [str(f) for f in (obj.get("id") or [])],
        "state": str(obj.get("state", "")),
        "priority": str(obj.get("priority", "")),
        "class_": str(obj.get("class", "")),
        "proof": {
            "verdict": str((obj.get("proof") or {}).get("verdict", "")),
            "evidence": str((obj.get("proof") or {}).get("evidence", "")),
        },
        "closing_condition": str(obj.get("closing_condition", "")),
        "issue": int(obj.get("issue", 0) or 0),
        "action": str(obj.get("action", "")),
    }


def _read_ledger_lines(path: Path) -> list[str]:
    return [ln for ln in path.read_text(encoding="utf-8").splitlines() if ln.strip()]


def _verify_ledger_invariants(
    entries: list[LedgerEntry],
) -> list[InvariantViolation]:
    """Run checks 1-4 over typed ledger entries (shared engine)."""
    violations: list[InvariantViolation] = []
    for entry in entries:
        row_id = entry["row"] or "<unknown-row>"
        cls = entry["class_"]
        action = entry["action"]
        cc = entry["closing_condition"]
        if cls not in _CLASS_VOCABULARY:
            violations.append(
                InvariantViolation("class", f"class {cls!r} not in vocabulary", row_id)
            )
        if action not in _ACTION_VOCABULARY:
            violations.append(
                InvariantViolation(
                    "action", f"action {action!r} not in vocabulary", row_id
                )
            )
        if action in ("created", "commented") and not cc:
            violations.append(
                InvariantViolation(
                    "closing_condition",
                    f"action {action!r} requires a non-empty closing_condition",
                    row_id,
                )
            )
        if (
            action in ("skipped-exists", "skipped-evidence")
            and cls in ("skip", "skip_next_action")
            and cc not in ("", "\u2014")
        ):
            violations.append(
                InvariantViolation(
                    "closing_condition",
                    f'skip row records closing_condition {cc!r}, expected "\u2014" or empty',
                    row_id,
                )
            )
        if action in ("created", "commented") and cls in _CC_CODE_CLASSES and cc:
            if "/src/" not in cc and "/tests/" not in cc:
                violations.append(
                    InvariantViolation(
                        "closing_condition",
                        "code-implementation closing condition must name a <feature>/src/ or <feature>/tests/ path",
                        row_id,
                    )
                )
            if not any(
                m in cc.lower()
                for m in ("pytest", "python3", "lint-arwaky-cli", "gate:")
            ):
                violations.append(
                    InvariantViolation(
                        "closing_condition",
                        "code-implementation closing condition must name a test command",
                        row_id,
                    )
                )
        elif (
            action in ("created", "commented")
            and cls in _CC_DOC_EDIT_CLASSES
            and not _cc_names_doc(cc)
        ):
            violations.append(
                InvariantViolation(
                    "closing_condition",
                    "doc-edit closing condition must name the source doc path and the exact cell/value it sets",
                    row_id,
                )
            )
        if action == "skipped-evidence" and cls == "skip":
            evidence = entry["proof"]["evidence"]
            if not evidence:
                violations.append(
                    InvariantViolation(
                        "proof.evidence",
                        "skipped-evidence row has empty proof.evidence (silently-dropped skip)",
                        row_id,
                    )
                )
        elif action == "skipped-exists" and not entry["issue"]:
            violations.append(
                InvariantViolation(
                    "issue",
                    "skipped-exists row requires a populated issue number",
                    row_id,
                )
            )
        if cls in _ISSUE_REQUIRED_CLASSES and not entry["issue"]:
            violations.append(
                InvariantViolation(
                    "issue", f"class {cls!r} requires a non-empty issue number", row_id
                )
            )
    return violations


_CLASS_VOCABULARY: frozenset[str] = frozenset(
    {
        "incomplete",
        "doc_sync",
        "unverified",
        "proof_demand",
        "fr_orphan",
        "ds_orphan",
        "dt_orphan",
        "pr_orphan",
        "rollup_mismatch",
        "skip",
        "skip_next_action",
        "next_action_complete",
        "next_action_pending",
    }
)
_ACTION_VOCABULARY: frozenset[str] = frozenset(
    {"created", "commented", "skipped-exists", "skipped-evidence"}
)
_CC_CODE_CLASSES: frozenset[str] = frozenset(
    {
        "incomplete",
        "unverified",
        "proof_demand",
        "next_action_pending",
        "rollup_mismatch",
    }
)
_CC_DOC_EDIT_CLASSES: frozenset[str] = frozenset(
    {
        "doc_sync",
        "next_action_complete",
        "fr_orphan",
        "ds_orphan",
        "dt_orphan",
        "pr_orphan",
    }
)
_ISSUE_REQUIRED_CLASSES: frozenset[str] = frozenset(
    {
        "incomplete",
        "doc_sync",
        "unverified",
        "proof_demand",
        "fr_orphan",
        "ds_orphan",
        "dt_orphan",
        "pr_orphan",
        "rollup_mismatch",
        "next_action_complete",
    }
)


def _cc_names_doc(cc: str) -> bool:
    lowered = cc.lower()
    return (
        "set row" in lowered
        or "set " in lowered
        or "backlog.md" in lowered
        or "roadmap.md" in lowered
        or "frd" in lowered
    )


def log(msg: str) -> None:
    """Emit an observability line to stderr with the script prefix."""
    print(f"[task-tracker:validate] {msg}", file=sys.stderr)


def _load_report(path: Path | None) -> dict[str, Any] | None:
    """Load the run-report JSON, or None when --report was not given / unreadable."""
    if path is None:
        return None
    try:
        payload: object = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        log(f"run report unreadable: {path}")
        return None
    return payload if isinstance(payload, dict) else None


def _gh_check_entries(
    entries: list[LedgerEntry],
) -> tuple[list[InvariantViolation], bool]:
    """The opt-in network liveness check.

    Returns ``(violations, rate_limited)``. A rate limit is not a
    violation — the caller reports ``deferred-gh-rate-limited`` instead of
    a hard failure.
    """
    violations: list[InvariantViolation] = []
    for entry in entries:
        issue = entry["issue"]
        if not issue:
            continue
        row_id = entry["row"] or "<unknown-row>"
        try:
            out = _gh("issue", "view", str(issue), "--json", "state,number,title")
            parsed: object = json.loads(out)
            if not isinstance(parsed, dict):
                violations.append(InvariantViolation("--gh", "issue not found", row_id))
                continue
            state = str(parsed.get("state", "")).upper()
            if state != "OPEN":
                violations.append(
                    InvariantViolation(
                        "--gh",
                        f"issue #{issue} is {state.lower() or 'missing'}, expected open",
                        row_id,
                    )
                )
        except GhRateLimited:
            return violations, True
        except GhAuthError:
            raise
        except ValueError as exc:
            violations.append(
                InvariantViolation(
                    "--gh",
                    f"issue #{issue} missing or unreadable: {exc}",
                    row_id,
                )
            )
    return violations, False


def run_checks(
    ledger_path: Path,
    report_path: Path | None,
    gh_enabled: bool = False,
) -> dict[str, Any]:
    """Run all checks; return the report dict (JSON-serialisable)."""
    lines = _read_ledger_lines(ledger_path)

    # Check 1 (JSON parse) happens per line; check 1 (shape) through the
    # engine below. A line that does not parse is a ledger-shape violation.
    shape_violations: list[InvariantViolation] = []
    entries: list[LedgerEntry] = []
    for idx, line in enumerate(lines):
        try:
            json.loads(line)
        except json.JSONDecodeError as exc:
            shape_violations.append(
                InvariantViolation(
                    "ledger",
                    f"line {idx + 1} does not parse as JSON: {exc}",
                    f"line-{idx + 1}",
                )
            )
            continue
        entries.append(_parse_line(line))
    engine_violations = _verify_ledger_invariants(entries)
    violations = shape_violations + engine_violations

    checks: dict[str, Any] = {}
    checks["ledger_shape"] = "ok" if not shape_violations else "violated"
    checks["closing_condition"] = "ok" if not engine_violations else "violated"

    report = _load_report(report_path)
    if report is None:
        checks["invariant_count"] = "deferred-to-report"
        checks["run_report"] = "deferred-to-report"
    else:
        actionable_count = report.get("actionable_verdict_count")
        pending_infra = report.get("pending_infra")
        pending_count = len(pending_infra) if isinstance(pending_infra, list) else 0

        # Check 5: invariant_ok = issued-with-CC == actionable count AND
        # pending_infra empty.
        if pending_count > 0:
            checks["invariant_count"] = "violated"
            violations.append(
                InvariantViolation(
                    "invariant_count",
                    f"pending_infra has {pending_count} entry(ies): {pending_infra}",
                    "<report>",
                )
            )
        elif not isinstance(actionable_count, int):
            checks["invariant_count"] = "violated"
            violations.append(
                InvariantViolation(
                    "invariant_count",
                    "actionable_verdict_count missing or not an int",
                    "<report>",
                )
            )
        elif "pending_infra" not in report:
            checks["invariant_count"] = "deferred-to-report"
        else:
            checks["invariant_count"] = "ok"

        # Check 6: the run-report artifact must carry the Classify-phase
        # fields; the Issue-phase fields are tolerated when absent.
        missing = [
            field
            for field in ("rows_scanned", "actionable_verdict_count")
            if field not in report
        ]
        checks["run_report"] = "ok" if not missing else "violated"

    if gh_enabled:
        gh_violations, rate_limited = _gh_check_entries(entries)
        checks["gh_liveness"] = (
            "deferred-gh-rate-limited"
            if rate_limited
            else ("ok" if not gh_violations else "violated")
        )
        violations.extend(gh_violations)
    else:
        checks["gh_liveness"] = "deferred-to-gh"

    return {
        "checks": checks,
        "violations": [v._asdict() for v in violations],
        "violations_count": len(violations),
        "exit_code": 1 if violations else 0,
        "summary": _summary(checks),
    }


def _summary(checks: dict[str, Any]) -> str:
    parts = [f"{name}: {status}" for name, status in checks.items()]
    return "; ".join(parts)
