"""Issue classify capability (AES capabilities layer).

Implements IIssueClassifyProtocol: applies the deterministic
pre-verifier classes to a ScanOutput document. Pure over JSON: no gh, no
network, no reads of the feature source trees. Folded from the
standalone classify.py.

Classification is always no-trust: every Done row demands proof, and
the verify step resolves it to ``skip`` or ``unverified``.

Deterministic classes:

- ``incomplete``        — state in {Ready, In Progress, In Review} or unknown
- ``proof_demand``      — state is Done (verify step resolves to skip or unverified)
- ``fr_orphan``         — FR-id set difference, both directions
- ``rollup_mismatch``   — roll-up claimed state != effective state
"""

from __future__ import annotations

import datetime
import sys
from typing import Any

from issue.src.taxonomy_issue_constant import (
    DATE_RE,
    RANK_ORDER,
    STALENESS_DAYS,
    STATE_RANK,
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
    """Deterministic row class from the state column.

    - ``Done`` -> ``proof_demand`` (verify step resolves to skip or unverified)
    - ``Ready`` / ``In Progress`` / ``In Review`` / unknown -> ``incomplete``
    """
    s = state.strip().lower()
    if s == "done":
        return "proof_demand"
    return "incomplete"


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
    today: str | None = None,
) -> dict[str, Any]:
    """Apply the deterministic classification table to a ScanOutput dict.

    Classification is always no-trust: Done rows become ``proof_demand``
    and are resolved by the verify step. There is no trust mode toggle.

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
        source_doc = str(row.get("source_doc") or "")
        updated = str(row.get("updated") or "")

        stale = _staleness_flag(updated, today_tuple)
        if stale:
            staleness_flags.append(
                {"row_id": row_id, "feature": feature, "updated": updated}
            )

        classification = _row_state_category(state)

        effective = feature_effective.get(feature, "Done")
        classified_rows.append(
            {
                "row_id": row_id,
                "feature": feature,
                "classification": classification,
                "effective_state": effective,
                "staleness_flag": stale,
                "closing_condition": None,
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
        if cls == "incomplete":
            counts["open"] += 1
        elif cls == "proof_demand":
            counts["pending_infra"] += 1
    return counts
