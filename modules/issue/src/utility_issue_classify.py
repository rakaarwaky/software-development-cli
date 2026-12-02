"""Issue classify capability (AES capabilities layer).

Implements IIssueClassifyProtocol: applies the deterministic
pre-verifier classes to a ScanOutput document. Pure over JSON: no gh, no
network, no reads of the feature source trees. Folded from the
standalone classify.py.

Deterministic classes:

- ``incomplete``          — state in {Ready, In Progress, In Review}
- ``skip_next_action``    — the row *has* a Next Action column and the
                            cell is empty, or exactly one word that is
                            ``none`` / ``<skip>`` (case-insensitive).
- ``skip``                — Done under --trust-mode trust
- ``proof_demand``        — Done under --trust-mode no-trust
- ``fr_orphan``           — FR-id set difference, both directions
- ``rollup_mismatch``     — roll-up claimed state != effective state
- ``next_action_pending`` — generated when a pending Next Action cell is
                            present; closing conditions come from the
                            templates module.
"""

from __future__ import annotations

import datetime
import re
import sys
from typing import Any

# Closing-condition templates (SSOT for doc-determinable strings).
_NEXT_ACTION_PENDING_TEMPLATE = (
    "{feature}/src/ implements {action_description}, exercised by "
    "{test_file_path}; {test_command} passes; then set row "
    '{row_id} Next Action to "done" in {source_doc}.'
)
_SKIP_NEXT_ACTION_TEMPLATE = "\u2014"


def _closing_condition_next_action_pending(
    feature: str,
    row_id: str,
    action_description: str,
    test_file: str,
    test_command: str,
    source_doc: str,
) -> str:
    if "/tests/" in test_file:
        test_file_path = test_file
    else:
        test_file_path = f"{feature}/tests/{test_file}"
    return _NEXT_ACTION_PENDING_TEMPLATE.format(
        feature=feature,
        row_id=row_id,
        action_description=action_description,
        test_file_path=test_file_path,
        test_command=test_command,
        source_doc=source_doc,
    )


def _closing_condition_skip_next_action() -> str:
    return _SKIP_NEXT_ACTION_TEMPLATE


from issue.src.taxonomy_issue_constant import (
    ADVANCE_CLAUSE_RE,
    DATE_RE,
    RANK_ORDER,
    STALENESS_DAYS,
    STATE_RANK,
    TEST_CLAUSE_RE,
    TEST_CMD_RE,
    TEST_PATH_RE,
)


def log(msg: str) -> None:
    print(f"[task-tracker:classify] {msg}", file=sys.stderr)


def _state_rank(state: str) -> int:
    return STATE_RANK.get(state.strip().lower(), 99)


def _effective_state(states: list[str]) -> str | None:
    """Worst state present, ranked In Progress > In Review > Ready > Done.
    Returns None if states is empty.
    """
    ranks = [_state_rank(s) for s in states]
    if not ranks:
        return None
    best = min(ranks)
    if best == 99:
        # Unknown state name: treat as incomplete, not Done.
        return "In Progress"
    return RANK_ORDER[best]


def _rollup_effective(feature: str, feature_effective: dict[str, str | None]) -> str:
    """Effective state for a roll-up claim on ``feature``.

    Roll-up features come in path form (``modules/tools`` from a Feature
    Roll-up ID cell, ``crates/filesystem`` from an aes-docs Backlog link)
    while rows group under the bare feature name. Try the key as given,
    then its last path segment. If a feature has rows, returns its worst state.
    If a feature has 0 rows, effective state is 'Empty'.
    If feature is entirely unknown, defaults to 'Done'.
    """
    if feature in feature_effective:
        eff = feature_effective[feature]
        return eff if eff is not None else "Empty"
    base = feature.rstrip("/").split("/")[-1]
    if base in feature_effective:
        eff = feature_effective[base]
        return eff if eff is not None else "Empty"
    return "Done"


def _is_skip_next_action(cell: str) -> bool:
    """Engine Fix 1 rule.

    Skip only when the trimmed cell is empty, or exactly one word and that
    word is ``none`` / ``<skip>`` (case-insensitive). Multi-word cells that
    merely contain ``none`` are NOT skipped.
    """
    trimmed = cell.strip()
    words = len(trimmed.split())
    return words == 0 or (words == 1 and trimmed.lower() in ("none", "<skip>"))


def _collect_orphans(
    group: dict[str, Any],
    feature: str,
    target_doc: str,
    declared_key: str,
    referenced_key: str,
) -> list[dict[str, Any]]:
    orphans: list[dict[str, Any]] = []
    declared = set(group.get(declared_key, []))
    referenced = set(group.get(referenced_key, []))
    for item_id in sorted(declared - referenced):
        orphans.append(
            {
                "id": item_id,
                "feature": feature,
                "direction": "declared-not-referenced",
                "target_doc": target_doc,
                "closing_condition": None,
            }
        )
    for item_id in sorted(referenced - declared):
        orphans.append(
            {
                "id": item_id,
                "feature": feature,
                "direction": "referenced-not-declared",
                "target_doc": target_doc,
                "closing_condition": None,
            }
        )
    return orphans


def _row_state_category(state: str) -> str:
    """Deterministic row class from the state column."""
    s = state.strip().lower()
    if s in ("ready", "in progress", "in review"):
        return "incomplete"
    # Unknown states: hand to the verifier as incomplete.
    return "incomplete"


def _parse_next_action_check(cell: str) -> dict[str, Any]:
    """Build the next_action_check payload for a pending Next Action cell.

    ``action_text`` is the trimmed cell minus the doc-advance clause and
    the trailing test-command clause (the template re-appends both);
    ``test_command`` and ``test_file`` are pulled from the cell when
    parseable, otherwise null.
    """
    trimmed = cell.strip()
    action_text = ADVANCE_CLAUSE_RE.sub("", trimmed).strip()
    action_text = TEST_CLAUSE_RE.sub("", action_text).strip().rstrip(";").strip()
    test_cmd_match = TEST_CMD_RE.search(trimmed)
    test_file_match = TEST_PATH_RE.search(trimmed)
    test_cmd = test_cmd_match.group(1).strip() if test_cmd_match else None
    if test_cmd:
        test_cmd = re.sub(r"\s+passes$", "", test_cmd).strip()
    return {
        "action_text": action_text,
        "test_command": test_cmd,
        "test_file": test_file_match.group(1) if test_file_match else None,
    }


def _staleness_flag(updated: str, today: tuple[int, int, int]) -> bool:
    """True when the row's Updated date is more than STALENESS_DAYS old."""
    if not updated:
        return False
    match = DATE_RE.search(updated)
    if not match:
        return False
    y, m, d = int(match.group(1)), int(match.group(2)), int(match.group(3))
    delta_days = (
        datetime.date(today[0], today[1], today[2]) - datetime.date(y, m, d)
    ).days
    return delta_days > STALENESS_DAYS


def classify_scan(
    scan: dict[str, Any],
    trust_mode: str = "no-trust",
    today: str | None = None,
) -> dict[str, Any]:
    """Apply the deterministic classification table to a ScanOutput dict.

    ``today`` (``YYYY-MM-DD``) overrides the staleness reference date in
    tests; production runs use the real date.
    """
    if today:
        try:
            today_date = datetime.date.fromisoformat(today)
        except ValueError as exc:
            raise SystemExit(f"classify.py: invalid --today {today!r}: {exc}") from exc
        today_tuple = (today_date.year, today_date.month, today_date.day)
    else:
        tz = datetime.UTC
        now = datetime.datetime.now(tz).date()
        today_tuple = (now.year, now.month, now.day)

    rows_in = scan.get("rows", [])

    # FR groups: `fr_groups` is the sole input — scan.py emits it
    # unconditionally, so a missing key means no FR data to check.
    fr_groups: dict[str, dict[str, Any]] = scan.get("fr_groups", {})

    # Group rows by feature for effective-state computation.
    feature_rows: dict[str, list[dict[str, Any]]] = {}
    for row in rows_in:
        feature_rows.setdefault(str(row.get("feature") or "root"), []).append(row)

    feature_effective: dict[str, str | None] = {}
    for feature, frows in feature_rows.items():
        states = [str(r.get("state") or "unknown") for r in frows]
        feature_effective[feature] = _effective_state(states)

    classified_rows: list[dict[str, Any]] = []
    staleness_flags: list[dict[str, Any]] = []

    for row in rows_in:
        row_id = str(row.get("id") or "")
        feature = str(row.get("feature") or "root")
        state = str(row.get("state") or "unknown")
        # Key present: the doc has a Next Action column — Engine Fix 1
        # applies (empty / `none` / `<skip>` -> skip_next_action).
        # Key absent: aes-docs Aspect/Detail entry rows carry no Next
        # Action column — skip never fires and the State row classifies.
        has_next_action = "next_action" in row
        next_action = str(row.get("next_action") or "")
        source_doc = str(row.get("source_doc") or "")
        updated = str(row.get("updated") or "")

        stale = _staleness_flag(updated, today_tuple)
        if stale:
            staleness_flags.append(
                {"row_id": row_id, "feature": feature, "updated": updated}
            )

        next_action_check: dict[str, Any] | None = None
        classification: str
        closing_condition: str | None = None

        if trust_mode == "trust" and state.strip().lower() == "done":
            classification = "skip"
        elif trust_mode != "trust" and state.strip().lower() == "done":
            # no-trust: a Done row is a proof demand for the verifier.
            classification = "proof_demand"
        elif has_next_action and _is_skip_next_action(next_action):
            classification = "skip_next_action"
            closing_condition = _closing_condition_skip_next_action()
        else:
            # Ready / In Progress / In Review / unknown states.
            state_class = _row_state_category(state)
            if next_action.strip() and not _is_skip_next_action(next_action):
                next_action_check = _parse_next_action_check(next_action)
                test_cmd = (
                    next_action_check.get("test_command") or "the row's test command"
                )
                test_file = (
                    next_action_check.get("test_file") or "the feature's test file"
                )
                classification = "next_action_pending"
                closing_condition = _closing_condition_next_action_pending(
                    feature=feature,
                    row_id=row_id,
                    action_description=next_action_check.get("action_text")
                    or next_action,
                    test_file=test_file,
                    test_command=test_cmd,
                    source_doc=source_doc,
                )
            else:
                classification = state_class

        effective = feature_effective.get(feature, "Done")
        classified_rows.append(
            {
                "row_id": row_id,
                "feature": feature,
                "classification": classification,
                "next_action_check": next_action_check,
                "effective_state": effective,
                "staleness_flag": stale,
                "closing_condition": closing_condition,
            }
        )

    # FR/DS/DT/PR orphans: set difference in both directions, per feature group.
    fr_orphans: list[dict[str, Any]] = []
    ds_orphans: list[dict[str, Any]] = []
    dt_orphans: list[dict[str, Any]] = []
    pr_orphans: list[dict[str, Any]] = []

    for feature, group in fr_groups.items():
        if feature == "root":
            target_doc = "ROADMAP.md"
        else:
            target_doc = f"{feature}/BACKLOG.md"

        fr_orphans.extend(
            _collect_orphans(group, feature, target_doc, "fr_declared", "fr_referenced")
        )
        ds_orphans.extend(
            _collect_orphans(group, feature, target_doc, "ds_declared", "ds_referenced")
        )
        dt_orphans.extend(
            _collect_orphans(group, feature, target_doc, "dt_declared", "dt_referenced")
        )
        pr_orphans.extend(
            _collect_orphans(group, feature, target_doc, "pr_declared", "pr_referenced")
        )

    # Roll-up mismatch: claimed state vs effective state per feature.
    rollup_mismatches: list[dict[str, Any]] = []
    for rollup in scan.get("rollups", []):
        feature = str(rollup.get("feature") or "root")
        claimed = str(rollup.get("claimed_state") or "")
        if not claimed:
            continue
        effective = _rollup_effective(feature, feature_effective)
        if claimed.strip().lower() != effective.strip().lower():
            rollup_mismatches.append(
                {
                    "feature": feature,
                    "claimed": claimed,
                    "effective": effective,
                    "verdict": "rollup_mismatch",
                    "closing_condition": None,
                }
            )

    counts = _verdict_counts(
        classified_rows,
        fr_orphans,
        ds_orphans,
        dt_orphans,
        pr_orphans,
        rollup_mismatches,
    )
    all_orphans = fr_orphans + ds_orphans + dt_orphans + pr_orphans
    output = {
        "rows": classified_rows,
        "fr_orphans": fr_orphans,
        "ds_orphans": ds_orphans,
        "dt_orphans": dt_orphans,
        "pr_orphans": pr_orphans,
        "rollup_mismatches": rollup_mismatches,
        "staleness_flags": staleness_flags,
        "trust_mode": trust_mode,
    }
    log(
        f"{len(classified_rows)} verdicts: "
        f"{counts['open']} open, {len(all_orphans)} orphan, "
        f"{counts['rollup_mismatch']} rollup_mismatch, "
        f"{counts['skip']} skip, {counts['pending_infra']} pending-infra"
    )
    return output


def _verdict_counts(
    rows: list[dict[str, Any]],
    fr_orphans: list[dict[str, Any]],
    ds_orphans: list[dict[str, Any]],
    dt_orphans: list[dict[str, Any]],
    pr_orphans: list[dict[str, Any]],
    rollups: list[dict[str, Any]],
) -> dict[str, int]:
    """Deterministic pre-verifier counts; verifier-owned buckets are 0 here."""
    counts = {
        "open": 0,
        "fr_orphan": 0,
        "ds_orphan": 0,
        "dt_orphan": 0,
        "pr_orphan": 0,
        "rollup_mismatch": 0,
        "skip": 0,
        "pending_infra": 0,
    }
    counts["fr_orphan"] = len(fr_orphans)
    counts["ds_orphan"] = len(ds_orphans)
    counts["dt_orphan"] = len(dt_orphans)
    counts["pr_orphan"] = len(pr_orphans)
    counts["rollup_mismatch"] = len(rollups)
    for row in rows:
        cls = row["classification"]
        if cls in ("incomplete", "next_action_pending"):
            counts["open"] += 1
        elif cls in ("skip", "skip_next_action"):
            counts["skip"] += 1
        elif cls == "proof_demand":
            counts["pending_infra"] += 1
    return counts
