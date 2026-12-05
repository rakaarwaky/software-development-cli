"""Issue scan capability (AES capabilities layer).

Implements IIssueScanProtocol: parses AES spec docs into ScanOutput JSON.
Reads the discovery JSON (the Rhai ``feature_schema`` object verbatim:
``{"root": [...], "features": [{"name", "dir", "docs"}]}``), reads the
listed spec docs, and emits an object with ``rows`` / ``fr`` /
``fr_groups`` / ``rollups`` plus per-doc ``docs`` bookkeeping.

Pure over files: no gh, no network. Folded from the standalone scan.py.
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path
from typing import Any

from issue.src.taxonomy_issue_constant import (
    ANY_HEADING_RE,
    DOC_STATE_RE,
    DS_ID_RE,
    DT_ID_RE,
    ENTRY_HEADING_RE,
    ENTRY_SECTIONS,
    FEATURE_DIR_MARKERS,
    FR_ID_RE,
    H2_RE,
    ID_HEADERS,
    MD_LINK_RE,
    PR_ID_RE,
    SEPARATOR_CELL_RE,
    STATE_HEADERS,
)
from issue.src.taxonomy_issue_vo import DocIds, ParsedDoc, Row, ScanDoc


def log(msg: str) -> None:
    print(f"[task-tracker:scan] {msg}", file=sys.stderr)


def _split_row(line: str) -> list[str]:
    """Split a markdown table row into cell values between the pipes."""
    cells = line.split("|")
    if cells and cells[0].strip() == "":
        cells = cells[1:]
    if cells and cells[-1].strip() == "":
        cells = cells[:-1]
    return [c.strip() for c in cells]


def _is_separator(cells: list[str]) -> bool:
    # A genuine separator row has one dash cell per column, so every cell
    # must match; do not skip empty cells from the check.
    return bool(cells) and all(SEPARATOR_CELL_RE.match(c) for c in cells)


def _header_names(headers: list[str]) -> set[str]:
    return {h.strip().lower().replace(" ", "_") for h in headers}


def _cell(headers: list[str], cells: list[str], name: str) -> str:
    target = name.strip().lower().replace(" ", "_")
    for idx, header in enumerate(headers):
        if idx < len(cells) and header.strip().lower().replace(" ", "_") == target:
            return cells[idx]
    return ""


def _extract_tables_ctx(
    doc_text: str,
) -> list[tuple[str, tuple[str, str] | None, list[str], list[list[str]]]]:
    """Extract every markdown table with its heading context.

    Returns ``(section, entry, headers, data_rows)`` where ``section`` is
    the normalized level-2 title in effect (``""`` before the first H2)
    and ``entry`` is the most recent aes-docs entry heading
    (``(entry_id, title)``) seen under that H2. A table is a consecutive
    run of lines starting with ``|``; the first line is the header, a dash
    separator line is dropped, the rest are data rows. A new H2 resets the
    section and clears the entry; a non-entry heading between an entry and
    its table also clears the entry, so only the entry heading that
    immediately frames a table resolves.
    """
    tables: list[tuple[str, tuple[str, str] | None, list[str], list[list[str]]]] = []
    section = ""
    entry: tuple[str, str] | None = None
    lines = doc_text.splitlines()
    i = 0
    while i < len(lines):
        line = lines[i]
        h2_match = H2_RE.match(line)
        if h2_match:
            section = h2_match.group("title").strip().lower()
            entry = None
        else:
            entry_match = ENTRY_HEADING_RE.match(line)
            if entry_match:
                entry = (
                    entry_match.group("id"),
                    (entry_match.group("title") or "").strip(),
                )
            elif ANY_HEADING_RE.match(line):
                entry = None
        if line.lstrip().startswith("|"):
            block = [line]
            i += 1
            while i < len(lines) and lines[i].lstrip().startswith("|"):
                block.append(lines[i])
                i += 1
            if len(block) < 2:
                continue
            headers = _split_row(block[0])
            data: list[list[str]] = []
            for row_line in block[1:]:
                cells = _split_row(row_line)
                if _is_separator(cells):
                    continue
                data.append(cells)
            if headers:
                tables.append((section, entry, headers, data))
            entry = None
            continue
        i += 1
    return tables


def _is_task_table(headers: list[str]) -> bool:
    """True for row tables: an ID (or Branch) column plus a State column,
    but no Feature column. A `Feature` column marks a roll-up table, not a
    task table — the ID column in a roll-up holds feature paths, not task IDs.
    """
    names = _header_names(headers)
    if "feature" in names:
        return False
    return bool(names & ID_HEADERS) and bool(names & STATE_HEADERS)


def _looks_like_rollup_table(headers: list[str]) -> bool:
    """Feature Roll-up: a Feature + State table, with or without an ID column."""
    names = _header_names(headers)
    return "feature" in names and "state" in names


def _is_aspect_detail_table(headers: list[str]) -> bool:
    """aes-docs entry table: ``| Aspect | Detail |`` with label rows."""
    names = _header_names(headers)
    return "aspect" in names and "detail" in names


def _aspect_rows(headers: list[str], data: list[list[str]]) -> dict[str, str]:
    """Map an Aspect|Detail table's row labels (first column) to values."""
    out: dict[str, str] = {}
    for cells in data:
        if not cells:
            continue
        label = cells[0].strip().lower()
        value = cells[1].strip() if len(cells) > 1 else ""
        if label:
            out[label] = value
    return out


def _feature_from_backlog_link(cell: str) -> str:
    """Resolve the feature dir from a Backlog cell's markdown link.

    ``[BACKLOG.md](crates/filesystem/BACKLOG.md)`` -> ``crates/filesystem``;
    a link without a feature-directory segment (e.g. root-relative) -> ``""``.
    """
    match = MD_LINK_RE.search(cell)
    if not match:
        return ""
    parts = match.group("path").split("/")
    for idx in range(len(parts) - 1):
        if parts[idx] in FEATURE_DIR_MARKERS:
            return f"{parts[idx]}/{parts[idx + 1]}"
    return ""


def parse_doc(
    doc_rel: str,
    text: str,
    feature: str,
    feature_dir: str,
) -> ParsedDoc:
    """Parse one spec doc.

    Returns ``ParsedDoc(rows, ids, rollups, doc_state, warnings)``.
    ``ids`` is a dict keyed by family ("fr_declared", "fr_referenced",
    "ds_declared", ...).

    Two shapes produce entries:

    - Column tables (ID/Branch + State, or Feature + State) — the
      agents-arwaky flat-table dialect.
    - aes-docs entry tables: an ``FR/DS/DT/PR-...`` H2-H4 heading inside
      ``## Backlog Status`` (task row) or ``## Roadmap Status`` (PR entry ->
      roll-up claim) followed by an ``| Aspect | Detail |`` table. Entry
      rows carry no ``next_action`` key: the Aspect/Detail shape has no
      Next Action column, so classification falls back to the State row.
    """
    rows: list[Row] = []
    fr_referenced: list[str] = []
    ds_referenced: list[str] = []
    dt_referenced: list[str] = []
    pr_referenced: list[str] = []
    rollups: list[dict[str, str]] = []
    warnings: list[str] = []

    for section, entry, headers, data in _extract_tables_ctx(text):
        if _is_task_table(headers):
            for cells in data:
                if not cells:
                    continue
                row_id = _cell(headers, cells, "ID")
                if not row_id:
                    row_id = _cell(headers, cells, "Branch")
                if len(cells) < len(headers):
                    warnings.append(
                        f"malformed row ({len(cells)} cells, expected {len(headers)}): {doc_rel}"
                    )
                if not row_id:
                    warnings.append(f"row with empty ID/Branch cell: {doc_rel}")
                state = _cell(headers, cells, "State") or "unknown"
                for cell_val in cells:
                    fr_referenced.extend(FR_ID_RE.findall(cell_val))
                    ds_referenced.extend(DS_ID_RE.findall(cell_val))
                    dt_referenced.extend(DT_ID_RE.findall(cell_val))
                    pr_referenced.extend(PR_ID_RE.findall(cell_val))
                fr_cell = _cell(headers, cells, "FRD Ref")
                fr_refs = sorted(set(FR_ID_RE.findall(fr_cell))) if fr_cell else []
                title = _cell(headers, cells, "Work Item") or _cell(
                    headers, cells, "Item"
                )
                next_action = _cell(headers, cells, "Next Action")
                if not next_action:
                    next_action = _cell(headers, cells, "Item")
                rows.append(
                    {
                        "id": row_id,
                        "title": title,
                        "state": state,
                        "priority": _cell(headers, cells, "Priority") or "—",
                        "health": _cell(headers, cells, "Health") or "—",
                        "fr_refs": fr_refs,
                        "source_doc": doc_rel,
                        "row_text": " | ".join(cells),
                        "next_action": next_action,
                        "feature": feature,
                        "updated": _cell(headers, cells, "Updated") or "",
                    }
                )
        elif _looks_like_rollup_table(headers):
            for cells in data:
                # The ID cell carries the feature path (e.g. "modules/tools");
                # fall back to the Feature cell when the table has no ID column.
                feat_cell = (
                    _cell(headers, cells, "ID").strip()
                    or _cell(headers, cells, "Feature").strip()
                )
                if feat_cell:
                    rollups.append(
                        {
                            "feature": feat_cell,
                            "claimed_state": _cell(headers, cells, "State").strip(),
                        }
                    )
        elif entry and section in ENTRY_SECTIONS and _is_aspect_detail_table(headers):
            entry_id, entry_title = entry
            aspects = _aspect_rows(headers, data)
            if section == "roadmap status":
                # A Roadmap Status PR entry is a feature-index claim: the
                # roll-up state comes from its State row, the feature key
                # from the Backlog link (no link -> warning, no claim).
                if not entry_id.startswith("PR-"):
                    warnings.append(
                        f"non-PR entry in Roadmap Status: {doc_rel} ({entry_id})"
                    )
                    continue
                rollup_feature = _feature_from_backlog_link(aspects.get("backlog", ""))
                if rollup_feature:
                    rollups.append(
                        {
                            "feature": rollup_feature,
                            "claimed_state": aspects.get("state", "").strip(),
                        }
                    )
                    # Record this PR entry as referenced to prevent false-positive
                    # pr_orphan under root group.
                    pr_referenced.append(entry_id)
                else:
                    warnings.append(
                        f"Roadmap Status entry without a feature Backlog link: "
                        f"{doc_rel} ({entry_id})"
                    )
                    # Even without a feature link, record the PR as referenced
                    # to prevent false-positive orphan under root.
                    pr_referenced.append(entry_id)
                continue
            # Backlog Status entry -> task row. No next_action key on
            # purpose: the Aspect/Detail shape has no Next Action column.
            state = aspects.get("state", "") or "unknown"
            fr_refs = [entry_id] if entry_id.startswith("FR-") else []
            if entry_id.startswith("FR-"):
                fr_referenced.append(entry_id)
            elif entry_id.startswith("DS-"):
                ds_referenced.append(entry_id)
            elif entry_id.startswith("DT-"):
                dt_referenced.append(entry_id)
            elif entry_id.startswith("PR-"):
                pr_referenced.append(entry_id)
            aspect_text = " | ".join(
                f"{label}: {value}" for label, value in aspects.items()
            )
            rows.append(
                {
                    "id": entry_id,
                    "title": entry_title,
                    "state": state,
                    "priority": aspects.get("priority", "") or "—",
                    "health": "—",
                    "fr_refs": fr_refs,
                    "source_doc": doc_rel,
                    "row_text": (
                        f"{entry_id}: {entry_title} | {aspect_text}"
                        if entry_title
                        else f"{entry_id} | {aspect_text}"
                    ),
                    "feature": feature,
                    "updated": aspects.get("updated", ""),
                }
            )

    fr_declared = sorted(set(FR_ID_RE.findall(text)))
    ds_declared = sorted(set(DS_ID_RE.findall(text)))
    dt_declared = sorted(set(DT_ID_RE.findall(text)))
    pr_declared = sorted(set(PR_ID_RE.findall(text)))
    match = DOC_STATE_RE.search(text)
    doc_state = match.group("value") if match else None
    ids: DocIds = {
        "fr_declared": fr_declared,
        "fr_referenced": fr_referenced,
        "ds_declared": ds_declared,
        "ds_referenced": ds_referenced,
        "dt_declared": dt_declared,
        "dt_referenced": dt_referenced,
        "pr_declared": pr_declared,
        "pr_referenced": pr_referenced,
    }
    return ParsedDoc(
        rows=rows,
        ids=ids,
        rollups=rollups,
        doc_state=doc_state,
        warnings=warnings,
    )


def load_discovery(path: Path) -> tuple[list[str], dict[str, dict[str, Any]]]:
    """Flatten feature_schema JSON into ``(root_docs, {feature: {dir, docs}})``."""
    payload = json.loads(path.read_text(encoding="utf-8"))
    root_docs = [str(d) for d in payload.get("root", [])]
    features: dict[str, dict[str, Any]] = {}
    for feat in payload.get("features", []):
        name = str(feat.get("name", ""))
        if not name:
            continue
        features[name] = {
            "dir": str(feat.get("dir", "")),
            "docs": [str(d) for d in feat.get("docs", [])],
        }
    return root_docs, features


def _parse_backlog_fr_entries(
    backlog_text: str,
) -> list[dict[str, str]]:
    """Extract FR entries from a BACKLOG.md's Backlog Status section.

    Each ``### FR-<SCOPE>-NNN`` heading inside ``## Backlog Status`` is
    an FR entry with an ``| Aspect | Detail |`` table. Returns a list of
    dicts with the six fields: id, state, done, in-progress, risk,
    updated. Blank values are empty strings.
    """
    frs: list[dict[str, str]] = []
    section = ""
    entry_id = ""
    in_backlog_status = False

    lines = backlog_text.splitlines()
    i = 0
    while i < len(lines):
        line = lines[i]
        h2_match = H2_RE.match(line)
        if h2_match:
            section = h2_match.group("title").strip().lower()
            in_backlog_status = section == "backlog status"
            entry_id = ""
        elif in_backlog_status:
            entry_match = ENTRY_HEADING_RE.match(line)
            if entry_match:
                entry_id = entry_match.group("id")
                if not entry_id.startswith("FR-"):
                    entry_id = ""
            elif ANY_HEADING_RE.match(line):
                entry_id = ""
        if in_backlog_status and entry_id and line.lstrip().startswith("|"):
            block = [line]
            i += 1
            while i < len(lines) and lines[i].lstrip().startswith("|"):
                block.append(lines[i])
                i += 1
            if len(block) >= 2:
                headers = _split_row(block[0])
                aspects: dict[str, str] = {}
                for row_line in block[1:]:
                    cells = _split_row(row_line)
                    if _is_separator(cells):
                        continue
                    if not cells:
                        continue
                    label = cells[0].strip().lower()
                    value = cells[1].strip() if len(cells) > 1 else ""
                    if label:
                        aspects[label] = value
                frs.append(
                    {
                        "id": entry_id,
                        "state": aspects.get("state", ""),
                        "done": aspects.get("done", ""),
                        "in-progress": aspects.get("in_progress", aspects.get("in progress", "")),
                        "risk": aspects.get("risk", ""),
                        "updated": aspects.get("updated", ""),
                    }
                )
                entry_id = ""
        else:
            i += 1
    return frs


def build_pr_rollup(repo_root: str) -> list[dict[str, object]]:
    """Parse ROADMAP.md and build the PR-grouped rollup.

    Reads the repo's ``ROADMAP.md``, extracts every PR entry under
    ``## Roadmap Status`` (id, title, state, priority, backlog link),
    then reads each linked BACKLOG.md and extracts its FR entries.

    Returns a list of dicts matching the expected shape::

        {
            "id": "PR-SDC-001",
            "title": "CLI Surface",
            "state": "Done",
            "priority": "P0",
            "backlog": "modules/cli/BACKLOG.md",
            "frs": [
                {
                    "id": "FR-CLI-001",
                    "state": "Done",
                    "done": "...",
                    "in-progress": "",
                    "risk": "",
                    "updated": "2026-11-18"
                }
            ]
        }
    """
    roadmap_path = Path(repo_root) / "ROADMAP.md"
    if not roadmap_path.is_file():
        return []

    roadmap_text = roadmap_path.read_text(encoding="utf-8")
    prs: list[dict[str, object]] = []

    section = ""
    entry_id = ""
    in_roadmap_status = False

    lines = roadmap_text.splitlines()
    i = 0
    while i < len(lines):
        line = lines[i]
        h2_match = H2_RE.match(line)
        if h2_match:
            section = h2_match.group("title").strip().lower()
            in_roadmap_status = section == "roadmap status"
            entry_id = ""
        elif in_roadmap_status:
            entry_match = ENTRY_HEADING_RE.match(line)
            if entry_match:
                entry_id = entry_match.group("id")
                entry_title = (entry_match.group("title") or "").strip()
                if not entry_id.startswith("PR-"):
                    entry_id = ""
            elif ANY_HEADING_RE.match(line):
                entry_id = ""
        if in_roadmap_status and entry_id and line.lstrip().startswith("|"):
            block = [line]
            i += 1
            while i < len(lines) and lines[i].lstrip().startswith("|"):
                block.append(lines[i])
                i += 1
            if len(block) >= 2:
                headers = _split_row(block[0])
                aspects: dict[str, str] = {}
                for row_line in block[1:]:
                    cells = _split_row(row_line)
                    if _is_separator(cells):
                        continue
                    if not cells:
                        continue
                    label = cells[0].strip().lower()
                    value = cells[1].strip() if len(cells) > 1 else ""
                    if label:
                        aspects[label] = value

                backlog_cell = aspects.get("backlog", "")
                link_match = MD_LINK_RE.search(backlog_cell)
                backlog_path_rel = link_match.group("path") if link_match else ""

                frs: list[dict[str, str]] = []
                if backlog_path_rel:
                    backlog_file = Path(repo_root) / backlog_path_rel
                    if backlog_file.is_file():
                        frs = _parse_backlog_fr_entries(
                            backlog_file.read_text(encoding="utf-8")
                        )

                prs.append(
                    {
                        "id": entry_id,
                        "title": entry_title,
                        "state": aspects.get("state", ""),
                        "priority": aspects.get("priority", ""),
                        "backlog": backlog_path_rel,
                        "frs": frs,
                    }
                )
                entry_id = ""
        else:
            i += 1
    return prs


def run_scan(
    repo_root: str,
    discovery: str,
    out: str | None = None,
    features_filter: list[str] | None = None,
) -> dict[str, Any]:
    """Scan the docs named in discovery; return the ScanOutput dict."""
    started = time.perf_counter()
    root_docs, feature_map = load_discovery(Path(discovery))

    groups: list[tuple[str, str, list[str]]] = []
    if features_filter is None:
        if root_docs:
            groups.append(("root", ".", root_docs))
        for name, spec in feature_map.items():
            groups.append(
                (name, str(spec.get("dir", "")), [str(d) for d in spec.get("docs", [])])
            )
    else:
        for name in features_filter:
            if name == "root":
                if root_docs:
                    groups.append(("root", ".", root_docs))
            elif name in feature_map:
                spec = feature_map[name]
                groups.append(
                    (
                        name,
                        str(spec.get("dir", "")),
                        [str(d) for d in spec.get("docs", [])],
                    )
                )
            else:
                log(f"warning: --features {name} not in discovery JSON; skipping")

    all_rows: list[Row] = []
    fr_declared: list[str] = []
    fr_referenced: list[str] = []
    ds_declared: list[str] = []
    ds_referenced: list[str] = []
    dt_declared: list[str] = []
    dt_referenced: list[str] = []
    pr_declared: list[str] = []
    pr_referenced: list[str] = []
    fr_groups: dict[str, dict[str, list[str]]] = {}
    rollups: list[dict[str, str]] = []
    docs_out: list[ScanDoc] = []
    warnings: list[str] = []
    seen_rows: set[tuple[str, str]] = set()
    docs_scanned = 0
    seen_rollups: set[tuple[str, str]] = set()

    for name, dir_rel, docs in groups:
        group_fr_declared: list[str] = []
        group_fr_referenced: list[str] = []
        group_ds_declared: list[str] = []
        group_ds_referenced: list[str] = []
        group_dt_declared: list[str] = []
        group_dt_referenced: list[str] = []
        group_pr_declared: list[str] = []
        group_pr_referenced: list[str] = []
        for doc_rel in docs:
            docs_scanned += 1
            doc_path = Path(repo_root) / doc_rel
            try:
                text = doc_path.read_text(encoding="utf-8")
            except OSError:
                warnings.append(f"unreadable doc: {doc_rel}")
                docs_out.append(
                    {"doc": doc_rel, "rows": [], "warning": f"unreadable: {doc_rel}"}
                )
                continue
            parsed = parse_doc(doc_rel, text, name, dir_rel)
            doc_warnings = parsed.warnings
            doc_rollups = parsed.rollups
            rows = parsed.rows
            ids_map = parsed.ids

            warnings.extend(doc_warnings)
            fr_declared.extend(ids_map["fr_declared"])
            fr_referenced.extend(ids_map["fr_referenced"])
            ds_declared.extend(ids_map["ds_declared"])
            ds_referenced.extend(ids_map["ds_referenced"])
            dt_declared.extend(ids_map["dt_declared"])
            dt_referenced.extend(ids_map["dt_referenced"])
            pr_declared.extend(ids_map["pr_declared"])
            pr_referenced.extend(ids_map["pr_referenced"])
            group_fr_declared.extend(ids_map["fr_declared"])
            group_fr_referenced.extend(ids_map["fr_referenced"])
            group_ds_declared.extend(ids_map["ds_declared"])
            group_ds_referenced.extend(ids_map["ds_referenced"])
            group_dt_declared.extend(ids_map["dt_declared"])
            group_dt_referenced.extend(ids_map["dt_referenced"])
            group_pr_declared.extend(ids_map["pr_declared"])
            group_pr_referenced.extend(ids_map["pr_referenced"])
            for r in doc_rollups:
                r_key = (r.get("feature", ""), r.get("claimed_state", ""))
                if r_key not in seen_rollups:
                    seen_rollups.add(r_key)
                    rollups.append(r)
            kept: list[Row] = []
            for row in rows:
                key = (row["id"], row["source_doc"])
                if key in seen_rows:
                    continue
                seen_rows.add(key)
                kept.append(row)
            all_rows.extend(kept)
            warning: str | None = None
            if not kept:
                warning = f"in-scope zero rows: {doc_rel}"
            docs_out.append({"doc": doc_rel, "rows": kept, "warning": warning})
        fr_groups[name] = {
            "fr_declared": sorted(set(group_fr_declared)),
            "fr_referenced": sorted(set(group_fr_referenced)),
            "ds_declared": sorted(set(group_ds_declared)),
            "ds_referenced": sorted(set(group_ds_referenced)),
            "dt_declared": sorted(set(group_dt_declared)),
            "dt_referenced": sorted(set(group_dt_referenced)),
            "pr_declared": sorted(set(group_pr_declared)),
            "pr_referenced": sorted(set(group_pr_referenced)),
        }

    pr_rollup = build_pr_rollup(repo_root)

    output: dict[str, Any] = {
        "docs": docs_out,
        "rows": all_rows,
        "fr": {
            "fr_declared": sorted(set(fr_declared)),
            "fr_referenced": sorted(set(fr_referenced)),
            "ds_declared": sorted(set(ds_declared)),
            "ds_referenced": sorted(set(ds_referenced)),
            "dt_declared": sorted(set(dt_declared)),
            "dt_referenced": sorted(set(dt_referenced)),
            "pr_declared": sorted(set(pr_declared)),
            "pr_referenced": sorted(set(pr_referenced)),
        },
        "fr_groups": fr_groups,
        "rollups": rollups,
        "prs": pr_rollup,
        "warnings": warnings,
    }
    if out:
        with open(out, "w", encoding="utf-8") as fh:
            json.dump(output, fh, indent=2)
            fh.write("\n")
    else:
        print(json.dumps(output, indent=2))
    elapsed = time.perf_counter() - started
    log(
        f"scanned {docs_scanned} docs, {len(all_rows)} rows, "
        f"{len(groups)} features in {elapsed:.2f} s"
    )
    return output
