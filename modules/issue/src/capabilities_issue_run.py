"""Issue run capability (AES capabilities layer).

Implements IIssueRunProtocol: the issue-maker driver. One run covers one
repo. Direction: repo -> issues only. Never edits source, never creates
a branch, never opens a PR.

Default run is LIVE: steps 1-6 execute and ``gh issue create`` is called
for every actionable row. ``--dry-run`` executes steps 1-2 and prints
every would-be title/body/label without calling gh, writing ledger, or
running validate. Folded from the standalone run.py.
"""

from __future__ import annotations

import datetime
import json
import sys
from pathlib import Path
from typing import Any

from issue.src import utility_issue_cache as cache
from issue.src import utility_issue_classify as classify
from issue.src import utility_issue_ledger as ledger
from issue.src import utility_issue_scan as scan
from issue.src import utility_issue_validate as validate
from issue.src import utility_issue_verify as verify
from issue.src.contract_issue_protocol import IIssueRunProtocol
from issue.src.taxonomy_issue_constant import CATEGORY_LABELS
from issue.src.taxonomy_issue_request import IssueRequest, IssueResult
from issue.src.utility_issue_helper import (
    GhAuthError,
    GhRateLimited,
    gh,
    issue_worker_base,
    resolve_issue_context,
)


def log(msg: str) -> None:
    print(f"[task-tracker:run] {msg}", file=sys.stderr)


def _now_iso() -> str:
    return datetime.datetime.now(datetime.UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _gh_issue_create(title: str, body: str, labels: list[str]) -> int | None:
    """Create an issue via gh; return its number, or None on failure."""
    args = ["issue", "create", "--title", title, "--body", body]
    for label in labels:
        args += ["--label", label]
    try:
        out = gh(*args)
    except (GhAuthError, GhRateLimited):
        raise
    except (RuntimeError, OSError) as exc:
        log(f"gh issue create failed: {exc}")
        return None
    if out.isdigit():
        return int(out)
    digits = "".join(ch for ch in out.split("/")[-1] if ch.isdigit())
    return int(digits) if digits else None


def _ensure_labels(labels: list[str]) -> None:
    """Create labels if they do not already exist; ignore errors."""
    for label in labels:
        try:
            gh("label", "create", label, "--force")
        except (RuntimeError, OSError):
            # Label creation failed (likely already exists); continue
            pass


def _folder_key(feature: str) -> str:
    f = (feature or "root").strip()
    if f == "root":
        return "root"
    parts = f.split("/")
    last = parts[-1]
    if last == "shared":
        return "shared"
    return last


def _folder_title(folder: str, counts: dict[str, int]) -> str:
    parts = [f"{n} {cls}" for cls, n in counts.items() if n]
    counts_str = ", ".join(parts) or "0 actionable rows"
    return f"[task-tracker] [{folder}] [{counts_str}]"


def _folder_body(folder: str, rows: list[dict[str, Any]]) -> str:
    date = _now_iso()[:10]
    count = len(rows)
    lines: list[str] = []
    lines.append(
        f"Source: {folder} | {count} actionable rows | scanned by /issue-worker on {date}"
    )
    lines.append("")
    lines.append("## Rows")
    lines.append("")
    lines.append(
        "| Row | State | Priority | Classification | Task / Next Action | Evidence |"
    )
    lines.append("| --- | --- | --- | --- | --- | --- |")
    for r in rows:
        row_id = r.get("row_id") or r.get("id") or ""
        state = r.get("state", "unknown")
        priority = r.get("priority", "—")
        cls = r.get("classification", "")
        row_text = r.get("row_text", "") or ""
        evidence = r.get("row_text", "") or state
        lines.append(
            f"| {row_id} | {state} | {priority} | {cls} | {row_text[:80]} | {evidence[:80]} |"
        )
    lines.append("")
    lines.append("## Roll-up check")
    claimed = (
        rows[0].get("claimed")
        or rows[0].get("claimed_state")
        or rows[0].get("state", "Done")
    )
    effective = rows[0].get("effective") or rows[0].get("effective_state") or "Done"
    offending = ", ".join(r.get("row_id") or r.get("id") or "?" for r in rows)
    lines.append(
        f"{folder}: roll-up claims {claimed}; backlog effective state {effective}; "
        f"offending rows: {offending}."
    )
    lines.append("")
    lines.append("## Closing conditions")
    lines.append("One per row, in the same order as the table above:")
    for r in rows:
        row_id = r.get("row_id") or r.get("id") or ""
        cc = r.get("closing_condition") or ""
        source_doc = r.get("source_doc") or r.get("target_doc") or ""
        lines.append(
            f"- {row_id}: Check: {cc}. "
            f"Advance: set row `{row_id}` `State` to `Done` in `{source_doc}` and write the "
            "commit SHA + command output into its evidence cell."
        )
    lines.append("")
    return "\n".join(lines)


def _dominant_category(classifications: list[str]) -> str:
    """Return the most frequent actionable classification as the label."""
    counts: dict[str, int] = {}
    for c in classifications:
        if c in CATEGORY_LABELS:
            counts[c] = counts.get(c, 0) + 1
    if not counts:
        return "incomplete"
    return max(counts, key=lambda k: counts[k])


def _run_validate(
    repo_root: str, ledger_path: str, report_path: str | None
) -> dict[str, Any]:
    result = validate.run_checks(
        Path(ledger_path), Path(report_path) if report_path else None
    )
    return result


def _enrich_rows(
    classified: dict[str, Any], scan_payload: dict[str, Any]
) -> list[dict[str, Any]]:
    """Merge scan row data into classified rows (classify.py drops most fields)."""
    scan_rows = {r.get("id"): r for r in scan_payload.get("rows", [])}
    enriched: list[dict[str, Any]] = []
    for r in classified.get("rows", []):
        merged = dict(scan_rows.get(r.get("row_id", r.get("id")), {}))
        merged.update(r)
        merged["row_id"] = r.get("row_id")
        enriched.append(merged)
    return enriched


def run(
    repo_root: str,
    discovery: str | None,
    scan_out: str | None,
    classify_out: str | None,
    dry_run: bool,
    ledger_path: str | None = None,
    report_path: str | None = None,
) -> int:
    started = _now_iso()
    # No-trust is the only trust posture: every Done row is re-verified
    # against its three proofs before it is skipped.
    trust_mode = "no-trust"
    repo = Path(repo_root).resolve()
    if not repo.is_dir():
        log(f"repo root not found: {repo}")
        return 1

    art_dir = issue_worker_base(repo)
    ledger_path = ledger_path or str(art_dir / "task-tracker-ledger.jsonl")
    report_path = report_path or str(art_dir / "task-tracker-report.json")
    scan_out = scan_out or str(art_dir / "task-tracker-scan.json")
    classify_out = classify_out or str(art_dir / "task-tracker-classify.json")

    disc = discovery or str(repo / "docs" / "feature_schema.json")
    if not Path(disc).is_file():
        alt_disc = art_dir / "task-tracker-discovery.json"
        alt_repo_disc = repo / "discovery.json"
        if alt_disc.is_file():
            disc = str(alt_disc)
        elif alt_repo_disc.is_file():
            disc = str(alt_repo_disc)
        else:
            log(f"discovery JSON not found: {disc}")
            return 1

    # Check cache staleness if scan_out exists
    cache_artifact = str(art_dir / "task-tracker-cache.json")
    docs_cached = False
    if Path(disc).is_file():
        try:
            cache_status = cache.check(repo, Path(disc), out=cache_artifact, quiet=True)
            uncached_docs: list[str] = [
                e.get("path", "")
                for e in cache_status.get("root", [])
                if not e.get("cached")
            ]
            for feat in cache_status.get("features", []):
                uncached_docs.extend(
                    e.get("path", "")
                    for e in feat.get("docs", [])
                    if not e.get("cached")
                )
            docs_cached = len(uncached_docs) == 0
            if not docs_cached:
                log(
                    f"cache invalidated ({len(uncached_docs)} uncached doc(s): {', '.join(uncached_docs[:5])}); rescanning"
                )
            else:
                log("cache hit: all discovery docs cached with matching sha256")
        except (OSError, json.JSONDecodeError, KeyError, ValueError) as exc:
            log(f"cache check failed ({exc}); rescanning")
            docs_cached = False

    # Step 1 — scan.
    scan_payload: dict[str, Any]
    if scan_out and Path(scan_out).is_file() and docs_cached:
        scan_payload = json.loads(Path(scan_out).read_text(encoding="utf-8"))
        log(f"read existing scan output: {scan_out}")
    else:
        scan_payload = scan.run_scan(str(repo), disc, out=scan_out)
        try:
            cache.check(repo, Path(disc), out=cache_artifact, refresh=True, quiet=True)
        except (OSError, json.JSONDecodeError, KeyError, ValueError) as exc:
            log(f"cache refresh warning: {exc}")

    # Step 2 — classify.
    classified: dict[str, Any]
    if classify_out and Path(classify_out).is_file() and docs_cached:
        classified = json.loads(Path(classify_out).read_text(encoding="utf-8"))
        # Verify trust_mode matches cached classification
        if classified.get("trust_mode") != trust_mode:
            log(
                f"cached classify has trust_mode={classified.get('trust_mode')}, expected {trust_mode}; reclassifying"
            )
            classified = classify.classify_scan(scan_payload, trust_mode=trust_mode)
            if classify_out:
                Path(classify_out).write_text(
                    json.dumps(classified, indent=2) + "\n", encoding="utf-8"
                )
        else:
            log(f"read existing classify output: {classify_out}")
    else:
        classified = classify.classify_scan(scan_payload, trust_mode=trust_mode)
        if classify_out:
            Path(classify_out).write_text(
                json.dumps(classified, indent=2) + "\n", encoding="utf-8"
            )

    # Step 2b — zero-trust verify (no-trust mode only).
    if trust_mode == "no-trust":
        verdict_doc = verify.verify_scan(scan_payload)
        classified = verify._apply_to_classified(classified, verdict_doc)
        log(
            f"verify: {len(verdict_doc['confirmed'])} confirmed, "
            f"{len(verdict_doc['unverified'])} unverified"
        )
        if classify_out:
            Path(classify_out).write_text(
                json.dumps(classified, indent=2) + "\n", encoding="utf-8"
            )

    rows = _enrich_rows(classified, scan_payload)
    fr_orphans = classified.get("fr_orphans", [])
    ds_orphans = classified.get("ds_orphans", [])
    dt_orphans = classified.get("dt_orphans", [])
    pr_orphans = classified.get("pr_orphans", [])
    rollup_mismatches = classified.get("rollup_mismatches", [])

    # Phase 1 report fields.
    actionable = {
        "open",
        "incomplete",
        "proof_demand",
        "doc_sync",
        "unverified",
        "rollup_mismatch",
        "fr_orphan",
        "ds_orphan",
        "dt_orphan",
        "pr_orphan",
        "next_action_complete",
        "next_action_pending",
    }
    incomplete = sum(1 for r in rows if r["classification"] == "incomplete")
    doc_sync = sum(1 for r in rows if r["classification"] == "doc_sync")
    unverified = sum(1 for r in rows if r["classification"] == "unverified")
    skipped = sum(
        1 for r in rows if r["classification"] in ("skip", "skip_next_action")
    )

    # Actionable rows.
    issued_rows: list[dict[str, Any]] = []
    pending_infra: list[str] = []

    for r in rows:
        cls = r["classification"]
        if cls not in actionable:
            continue
        cc = r.get("closing_condition") or ""
        if not cc:
            # Synthesize compliant closing condition for rows without one
            if cls in ("incomplete", "proof_demand"):
                feature = r.get("feature", "root")
                row_id = r.get("row_id", "")
                title = r.get("title") or row_id
                r["closing_condition"] = (
                    f"Implement {row_id} ({title}) in {feature}/src/, "
                    f"exercised by {feature}/tests/; "
                    f"gate: python3 -m pytest {feature}/tests -q passes"
                )
                cc = r["closing_condition"]
            else:
                pending_infra.append(r["row_id"])
                continue
        issued_rows.append(r)

    # Orphans and rollup mismatches are infra-owned but must reach
    # issued_rows to get an issue + ledger entry.
    orphan_families = [
        (fr_orphans, "fr_orphan"),
        (ds_orphans, "ds_orphan"),
        (dt_orphans, "dt_orphan"),
        (pr_orphans, "pr_orphan"),
    ]
    for orphan_list, orphan_cls in orphan_families:
        for o in orphan_list:
            item = dict(o)
            item.setdefault("classification", orphan_cls)
            item.setdefault("row_id", o.get("id", ""))
            # Populate source_doc from target_doc for orphans
            if not item.get("source_doc"):
                item["source_doc"] = o.get("target_doc") or "BACKLOG.md"
            target_doc = o.get("target_doc") or "BACKLOG.md"
            row_id = o.get("id", "")
            if not item.get("closing_condition"):
                item["closing_condition"] = (
                    f"Reconcile {row_id} in {target_doc}: set row {row_id} to Done"
                )
            issued_rows.append(item)

    for rm in rollup_mismatches:
        item = dict(rm)
        item.setdefault("classification", "rollup_mismatch")
        feat = rm.get("feature", "")
        item.setdefault("row_id", feat)
        # Populate source_doc from feature's BACKLOG.md for rollup mismatches
        if not item.get("source_doc"):
            item["source_doc"] = f"{feat}/BACKLOG.md"
        if not item.get("closing_condition"):
            item["closing_condition"] = (
                f"Reconcile {feat}/src/ state with roll-up claim; gate: python3 -m pytest {feat}/tests -q passes"
            )
        issued_rows.append(item)

    actionable_verdict_count = len(issued_rows)

    report_phase1: dict[str, Any] = {
        "rows_scanned": len(rows),
        "incomplete": incomplete,
        "doc_sync": doc_sync,
        "unverified": unverified,
        "fr_orphan": len(fr_orphans),
        "ds_orphan": len(ds_orphans),
        "dt_orphan": len(dt_orphans),
        "pr_orphan": len(pr_orphans),
        "skipped": skipped,
        "created": 0,
        "commented": 0,
        "rollup_mismatches": len(rollup_mismatches),
        "closing_conditions": actionable_verdict_count,
        "actionable_verdict_count": actionable_verdict_count,
    }

    # DRY-RUN: print would-be issues, exit 0. No ledger, no validate, no gh.
    if dry_run:
        by_folder: dict[str, list[dict[str, Any]]] = {}
        for r in issued_rows:
            by_folder.setdefault(r.get("folder", r.get("feature", "root")), []).append(
                r
            )
        log(
            f"DRY-RUN: {len(by_folder)} would-be folder issue(s); "
            f"{len(issued_rows)} total actionable rows; {len(pending_infra)} pending-infra"
        )
        for folder in sorted(by_folder):
            rows = by_folder[folder]
            counts: dict[str, int] = {}
            for r in rows:
                cls = r.get("classification", "")
                counts[cls] = counts.get(cls, 0) + 1
            title = _folder_title(folder, counts)
            body = _folder_body(folder, rows)
            classifications = [r.get("classification", "") for r in rows]
            labels = ["spec-issue", _dominant_category(classifications)]
            print("=" * 80)
            print(title)
            print("-" * 80)
            print(body)
            print("-" * 80)
            print(f"labels: {','.join(labels)}")
        print("=" * 80)
        if report_path:
            report = dict(report_phase1)
            report["pending_infra"] = pending_infra
            report["invariant_ok"] = len(pending_infra) == 0
            Path(report_path).write_text(
                json.dumps(report, indent=2) + "\n", encoding="utf-8"
            )
        return 0

    # Step 3-5 — open issues (live) + ledger.
    ledger_entries: list[dict[str, Any]] = []
    run_id = started[:10]

    def emit_ledger(
        row: dict[str, Any],
        cls: str,
        issue: int | None,
        action: str,
        evidence: str = "",
    ) -> None:
        fr = row.get("fr_refs") or []
        if not fr and row.get("fr"):
            fr = row["fr"]
        row_id_val = str(row.get("row_id") or row.get("id") or row.get("feature") or "")
        entry: dict[str, Any] = {
            "run": run_id,
            "row": row_id_val,
            "doc": row.get("source_doc") or row.get("target_doc") or "ROADMAP.md",
            "feature": row.get("feature", "root"),
            "folder": row.get("folder", row.get("feature", "root")),
            "fr": fr,
            "id": [row_id_val] if row_id_val else [],
            "state": row.get("state", "unknown"),
            "priority": row.get("priority", "—"),
            "class": cls,
            "proof": {"verdict": cls, "evidence": evidence},
            "closing_condition": row.get("closing_condition") or "—",
            "issue": int(issue or 0),
            "action": action,
        }
        if (
            entry["action"] in ("created", "commented")
            and not entry["closing_condition"]
        ):
            entry["closing_condition"] = "—"
        ledger_entries.append(entry)

    created_count = 0
    commented_count = 0

    try:
        _ensure_labels(
            [
                "spec-issue",
                "incomplete",
                "proof_demand",
                "open",
                "doc_sync",
                "unverified",
                "next_action_pending",
                "pr_orphan",
                "fr_orphan",
                "ds_orphan",
                "dt_orphan",
                "rollup_mismatch",
            ]
        )
        by_folder = {}
        for r in issued_rows:
            by_folder.setdefault(r.get("folder", r.get("feature", "root")), []).append(
                r
            )
        for folder in sorted(by_folder):
            rows = by_folder[folder]
            counts = {}
            for r in rows:
                cls = r.get("classification", "")
                counts[cls] = counts.get(cls, 0) + 1
            title = _folder_title(folder, counts)
            body = _folder_body(folder, rows)
            classifications = [r.get("classification", "") for r in rows]
            labels = ["spec-issue", _dominant_category(classifications)]
            try:
                issue = _gh_issue_create(title, body, labels)
            except GhAuthError as exc:
                log(f"GH_AUTH_REQUIRED: {exc}")
                return 1
            except GhRateLimited as exc:
                log(f"GH_RATE_LIMITED: {exc}")
                return 1
            if issue is None:
                log(f"issue creation failed or returned no id for: {title}")
                return 1
            created_count += 1
            for r in rows:
                cls = r.get("classification", "")
                emit_ledger(
                    r,
                    cls,
                    issue,
                    "created",
                    evidence=f"{cls}: {r.get('row_text', '')[:120]}",
                )
            ledger_p = Path(ledger_path)
            if not ledger_p.parent.is_dir():
                ledger_p.parent.mkdir(parents=True, exist_ok=True)
            for entry in ledger_entries:
                ledger.write_ledger_entry(ledger_p, entry)
            ledger_entries.clear()

        # Phase 2 — finalize report.
        if report_path:
            report = dict(report_phase1)
            report["created"] = created_count
            report["commented"] = commented_count
            report["pending_infra"] = pending_infra
            report["invariant_ok"] = len(pending_infra) == 0
            report["actionable_verdict_count"] = created_count + commented_count
            Path(report_path).write_text(
                json.dumps(report, indent=2) + "\n", encoding="utf-8"
            )
    except GhAuthError as exc:
        log(f"GH_AUTH_REQUIRED: {exc}")
        return 1
    except GhRateLimited as exc:
        log(f"GH_RATE_LIMITED: {exc}")
        return 1
    except (OSError, json.JSONDecodeError, KeyError, ValueError, RuntimeError) as exc:
        log(f"step 3-5 failed: {exc}")
        return 1

    # Step 6 — validate.
    try:
        result = _run_validate(str(repo), ledger_path, report_path)
    except GhAuthError:
        log(
            "GH_AUTH_REQUIRED: resolve auth with the github-workflow skill, or pass --dry-run"
        )
        return 1
    except RuntimeError as exc:
        log(f"validation failed: {exc}")
        return 1
    except (OSError, json.JSONDecodeError, KeyError, ValueError) as exc:
        log(f"validation failed: {exc}")
        return 1

    violations = result.get("violations", [])
    if violations:
        for v in violations:
            log(
                f"violation [{v.get('field')}] row {v.get('row_id')}: {v.get('message')}"
            )
        return 1

    log(
        f"run complete: {created_count} created, {commented_count} commented, "
        f"{len(pending_infra)} pending-infra, validate ok"
    )
    return 0


# ─── Block 1: Module Declaration ───────────────────────────────────────


def run_from_context(
    repo_root: str,
    discovery: str | None,
    dry_run: bool,
    scan_out: str | None = None,
    classify_out: str | None = None,
    ledger_path: str | None = None,
    report_path: str | None = None,
) -> int:
    """Drive the full pipeline over a context-resolved artifact dir.

    Wraps :func:`run`, letting the artifact paths default to the per-run
    ``IssueContext`` directory instead of the flat issue-worker base.
    """
    return run(
        repo_root,
        discovery,
        scan_out,
        classify_out,
        dry_run,
        ledger_path,
        report_path,
    )


class CapabilitiesIssueRun(IIssueRunProtocol):
    """Run capability: the full issue-worker pipeline driver."""

    # ─── Block 2: Module Contract ──────────────────────────────────────

    def run(self, request: IssueRequest) -> IssueResult:
        ctx = resolve_issue_context(request.path)
        code = run_from_context(
            str(ctx.repo_root),
            str(ctx.discovery),
            request.dry_run,
            str(ctx.scan_out),
            str(ctx.classify_out),
            str(ctx.ledger),
            str(ctx.report),
        )
        return IssueResult(payload={}, exit_code=code)

    # ─── Block 3: Module Helpers ───────────────────────────────────────

    def __repr__(self) -> str:
        return "CapabilitiesIssueRun()"


def main(argv: list[str] | None = None) -> int:
    """CLI entry for the run step (used by tests and direct runs)."""
    import argparse

    parser = argparse.ArgumentParser(prog="run.py")
    parser.add_argument("--repo-root", default=None)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)

    ctx = resolve_issue_context(args.repo_root)
    return run_from_context(
        str(ctx.repo_root),
        str(ctx.discovery),
        args.dry_run,
        str(ctx.scan_out),
        str(ctx.classify_out),
        str(ctx.ledger),
        str(ctx.report),
    )
