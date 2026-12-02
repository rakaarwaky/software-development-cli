from __future__ import annotations

import json
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent / "fixtures" / "sample_repo"


def _discovery() -> str:
    """Generate discovery JSON for the 3-tier sample repo fixture."""
    return json.dumps(
        {
            "root": ["ROADMAP.md"],
            "features": [
                {
                    "name": "modules/featurename",
                    "dir": "modules/featurename",
                    "docs": ["modules/featurename/BACKLOG.md"],
                },
                {
                    "name": "modules/surfacename",
                    "dir": "modules/surfacename",
                    "docs": ["modules/surfacename/BACKLOG.md"],
                },
                {
                    "name": "modules/shared",
                    "dir": "modules/shared",
                    "docs": ["modules/shared/BACKLOG.md"],
                },
                {
                    "name": "packages/featurename",
                    "dir": "packages/featurename",
                    "docs": ["packages/featurename/BACKLOG.md"],
                },
                {
                    "name": "packages/surfacename",
                    "dir": "packages/surfacename",
                    "docs": ["packages/surfacename/BACKLOG.md"],
                },
                {
                    "name": "packages/shared",
                    "dir": "packages/shared",
                    "docs": ["packages/shared/BACKLOG.md"],
                },
                {
                    "name": "crates/featurename",
                    "dir": "crates/featurename",
                    "docs": ["crates/featurename/BACKLOG.md"],
                },
                {
                    "name": "crates/surfacename",
                    "dir": "crates/surfacename",
                    "docs": ["crates/surfacename/BACKLOG.md"],
                },
                {
                    "name": "crates/shared",
                    "dir": "crates/shared",
                    "docs": ["crates/shared/BACKLOG.md"],
                },
            ],
        }
    )


from issue.src import utility_issue_scan as scan


def _run(
    tmp_path: Path | None = None, features_filter: list[str] | None = None
) -> dict[str, Any]:
    if tmp_path is not None:
        disc_path = tmp_path / "test-discovery.json"
        disc_path.write_text(_discovery(), encoding="utf-8")
        return scan.run_scan(
            str(REPO_ROOT), str(disc_path), features_filter=features_filter
        )
    # Fallback for callers that don't pass tmp_path
    import tempfile

    with tempfile.TemporaryDirectory() as td:
        disc_path = Path(td) / "test-discovery.json"
        disc_path.write_text(_discovery(), encoding="utf-8")
        return scan.run_scan(
            str(REPO_ROOT), str(disc_path), features_filter=features_filter
        )


def test_output_doc_paths_include_all_backlogs() -> None:
    result = _run()
    docs = [d["doc"] for d in result["docs"]]
    assert "modules/featurename/BACKLOG.md" in docs
    assert "modules/surfacename/BACKLOG.md" in docs
    assert "modules/shared/BACKLOG.md" in docs
    assert "packages/featurename/BACKLOG.md" in docs
    assert "crates/shared/BACKLOG.md" in docs
    # ROADMAP.md is in-scope with zero rows (it carries roll-ups, not task
    # rows) → expected "zero rows" warning. All feature BACKLOGs are clean.
    by_doc = {d["doc"]: d for d in result["docs"]}
    assert by_doc["ROADMAP.md"]["warning"] is not None
    for name in [
        "modules/featurename",
        "modules/surfacename",
        "modules/shared",
        "packages/featurename",
        "crates/shared",
    ]:
        d = by_doc[f"{name}/BACKLOG.md"]
        assert d["warning"] is None, f"unexpected warning for {d['doc']}"


def test_scan_rows_extracted() -> None:
    result = _run()
    rows = result["rows"]
    by_id = {r["id"]: r for r in rows}
    # modules/featurename has two entries.
    assert "FR-FEAT-001" in by_id
    assert "FR-FEAT-002" in by_id
    assert by_id["FR-FEAT-001"]["state"] == "In Progress"
    assert by_id["FR-FEAT-002"]["state"] == "Done"
    # crates/featurename has two entries.
    assert "FR-CRATE-001" in by_id
    assert by_id["FR-CRATE-001"]["state"] == "In Review"
    # modules/shared has DT entries.
    assert "DT-SHARED-001" in by_id
    assert by_id["DT-SHARED-001"]["state"] == "In Progress"
    # modules/surfacename has DS entries.
    assert "DS-SURF-001" in by_id
    assert by_id["DS-SURF-001"]["state"] == "In Progress"
    # Source doc paths are correct.
    assert by_id["FR-FEAT-001"]["source_doc"] == "modules/featurename/BACKLOG.md"
    assert by_id["FR-CRATE-001"]["source_doc"] == "crates/featurename/BACKLOG.md"


def test_fr_sets_extracted() -> None:
    result = _run()
    fr = result["fr"]
    # modules/featurename/BACKLOG.md declares FR-FEAT-001 and FR-FEAT-002;
    # references the same two.
    assert "FR-FEAT-001" in fr["fr_referenced"]
    assert "FR-FEAT-002" in fr["fr_referenced"]


def test_features_filter_limits_docs_and_unknown_feature_warns() -> None:
    result = _run(features_filter=["modules/featurename", "not-a-feature"])
    docs = [d["doc"] for d in result["docs"]]
    assert docs == ["modules/featurename/BACKLOG.md"]
    assert [r["id"] for r in result["rows"]] == [
        r["id"] for r in _run()["rows"] if r["feature"] == "modules/featurename"
    ]


def test_unreadable_doc_emits_empty_rows_and_warning(tmp_path: Path) -> None:
    discovery = tmp_path / "discovery.json"
    discovery.write_text(
        json.dumps(
            {
                "root": [],
                "features": [
                    {"name": "ghost", "dir": "ghost", "docs": ["ghost/BACKLOG.md"]},
                ],
            }
        ),
        encoding="utf-8",
    )
    result = scan.run_scan(str(REPO_ROOT), str(discovery))
    assert result["docs"] == [
        {
            "doc": "ghost/BACKLOG.md",
            "rows": [],
            "warning": "unreadable: ghost/BACKLOG.md",
        }
    ]
    assert result["rows"] == []
    assert "unreadable doc: ghost/BACKLOG.md" in result["warnings"]


def test_rollup_row_extracted() -> None:
    result = _run()
    rollup_states = {r["feature"]: r["claimed_state"] for r in result["rollups"]}
    assert rollup_states.get("modules/featurename") == "In Progress"


def test_rollups_key_carries_per_feature_claimed_state() -> None:
    result = _run()
    by_feature = {r["feature"]: r["claimed_state"] for r in result["rollups"]}
    assert by_feature["modules/featurename"] == "In Progress"
    assert by_feature["modules/surfacename"] == "Ready"
    assert by_feature["modules/shared"] == "In Progress"
    assert by_feature["packages/featurename"] == "In Progress"
    assert by_feature["crates/featurename"] == "Ready"
    assert by_feature["crates/surfacename"] == "In Progress"
    assert by_feature["crates/shared"] == "Done"


def test_fr_groups_keyed_per_feature() -> None:
    result = _run()
    groups = result["fr_groups"]
    assert "modules/featurename" in groups
    assert "modules/surfacename" in groups
    assert "crates/featurename" in groups
    # modules/featurename declares FR-FEAT-001 and FR-FEAT-002 in its BACKLOG.
    assert "FR-FEAT-001" in groups["modules/featurename"]["fr_referenced"]
    assert "FR-FEAT-002" in groups["modules/featurename"]["fr_referenced"]
    # crates/featurename declares FR-CRATE-001 and FR-CRATE-002.
    assert groups["crates/featurename"]["fr_declared"] == [
        "FR-CRATE-001",
        "FR-CRATE-002",
    ]
    # Root group has PR IDs.
    assert groups["root"]["pr_declared"] == ["PR-PLATFORM-001", "PR-SURFACE-001"]


def test_doc_state_line_captured_for_backlog_owned_feature() -> None:
    # modules/featurename/BACKLOG.md has `State: In Progress`; check parse_doc surfaces it.
    text = (REPO_ROOT / "modules/featurename" / "BACKLOG.md").read_text(
        encoding="utf-8"
    )
    parsed = scan.parse_doc(
        "modules/featurename/BACKLOG.md",
        text,
        "modules/featurename",
        "modules/featurename",
    )
    assert parsed.doc_state == "In Progress"
    assert "FR-FEAT-001" in parsed.ids["fr_declared"]
    assert "FR-FEAT-002" in parsed.ids["fr_declared"]
    # This BACKLOG carries no Feature Roll-up table, so no rollups.
    assert parsed.rollups == []


# --- aes-docs dialect: `## Roadmap Status` / `## Backlog Status` entry tables ---

_AES_ROADMAP = """# ROADMAP — sample

## Roadmap Status

### PR-SMP-001: filesystem

| Aspect       | Detail                                    |
|--------------|-------------------------------------------|
| Priority     | P0                                        |
| State        | Done                                      |
| Backlog      | [BACKLOG.md](crates/filesystem/BACKLOG.md) |
"""


def test_roadmap_status_entry_becomes_rollup_claim() -> None:
    parsed = scan.parse_doc("ROADMAP.md", _AES_ROADMAP, "root", ".")
    assert parsed.rows == []
    assert parsed.ids["fr_referenced"] == []
    assert parsed.rollups == [{"feature": "crates/filesystem", "claimed_state": "Done"}]
    assert parsed.warnings == []


_AES_BACKLOG = """# BACKLOG — filesystem

## Backlog Status

### FR-FS-001: reads a file

| Aspect       | Detail                            |
|--------------|-----------------------------------|
| State        | In Progress                       |
| Done         | Not done yet                      |
| Updated      | 2026-10-26                        |
"""


def test_backlog_status_entry_becomes_task_row_without_next_action() -> None:
    parsed = scan.parse_doc(
        "crates/filesystem/BACKLOG.md",
        _AES_BACKLOG,
        "crates/filesystem",
        "crates/filesystem",
    )
    assert parsed.rollups == []
    assert parsed.warnings == []
    assert len(parsed.rows) == 1
    row = parsed.rows[0]
    assert row["id"] == "FR-FS-001"
    assert row["title"] == "reads a file"
    assert row["state"] == "In Progress"
    assert row["updated"] == "2026-10-26"
    assert row["feature"] == "crates/filesystem"
    assert row["source_doc"] == "crates/filesystem/BACKLOG.md"
    # The Aspect/Detail shape has no Next Action column → no key at all,
    # so classify.py's Engine Fix 1 skip rule cannot fire on this row.
    assert "next_action" not in row
    # FR-family entries count as backlog references for the orphan check.
    assert row["fr_refs"] == ["FR-FS-001"]
    assert parsed.ids["fr_referenced"] == ["FR-FS-001"]


def test_bare_id_entry_heading_without_colon_is_a_row() -> None:
    # lint-arwaky's real crate BACKLOGs write `### FR-Filesystem-001` with
    # no `: title` — the template shows a title, the files often omit it.
    text = """# BACKLOG — filesystem

## Backlog Status

### FR-Filesystem-001

| Aspect | Detail |
| -------------- | --------------------------------------------- |
| State | Ready |
| Updated | 2026-09-29 |

## Reference

| Artifact | Purpose |
| --- | --- |
| PRD.md | spec |
"""
    parsed = scan.parse_doc(
        "crates/filesystem/BACKLOG.md",
        text,
        "crates/filesystem",
        "crates/filesystem",
    )
    # Mixed-case scopes register as declared too (FR_ID_RE is case-faithful).
    assert "FR-Filesystem-001" in parsed.ids["fr_declared"]
    assert parsed.warnings == []
    assert parsed.rollups == []
    assert len(parsed.rows) == 1
    row = parsed.rows[0]
    assert row["id"] == "FR-Filesystem-001"
    assert row["title"] == ""
    assert row["state"] == "Ready"
    assert row["fr_refs"] == ["FR-Filesystem-001"]
    assert parsed.ids["fr_referenced"] == ["FR-Filesystem-001"]
    assert "next_action" not in row
    # row_text carries the bare ID (no dangling colon + blank title).
    assert row["row_text"].startswith("FR-Filesystem-001 | ")


def test_entry_table_outside_status_section_is_ignored() -> None:
    # The same entry + Aspect/Detail shape under any other H2 (e.g. a PRD's
    # Project Requirements) is not a backlog row and not a roll-up claim.
    text = """# PRD

## Project Requirements

### PR-SMP-001: something

| Aspect | Detail |
|---|---|
| State | Done |
| Backlog | [BACKLOG.md](crates/x/BACKLOG.md) |
"""
    parsed = scan.parse_doc("PRD.md", text, "root", ".")
    assert parsed.rows == []
    assert parsed.rollups == []
    assert parsed.warnings == []


def test_roadmap_status_entry_without_feature_link_warns() -> None:
    text = _AES_ROADMAP.replace(
        "[BACKLOG.md](crates/filesystem/BACKLOG.md)", "BACKLOG.md"
    )
    parsed = scan.parse_doc("ROADMAP.md", text, "root", ".")
    assert parsed.rows == []
    assert parsed.rollups == []
    assert any("without a feature Backlog link" in w for w in parsed.warnings)


def test_entry_context_is_scoped_to_its_own_h2() -> None:
    # An entry heading under one H2 cannot authorize a table under the next:
    # a bare Aspect/Detail table under Backlog Status (no entry) yields
    # nothing, while the Roadmap Status entry above still yields its claim.
    text = _AES_ROADMAP + (
        "\n## Backlog Status\n\n| Aspect | Detail |\n|---|---|\n| State | Ready |\n"
    )
    parsed = scan.parse_doc("ROADMAP.md", text, "root", ".")
    assert parsed.rollups == [{"feature": "crates/filesystem", "claimed_state": "Done"}]
    assert parsed.rows == []
    assert parsed.warnings == []


def test_root_group_pr_declared_and_referenced() -> None:
    result = _run()
    # Check that root group has pr_declared
    root_group = result["fr_groups"]["root"]
    assert len(root_group["pr_declared"]) > 0
    parsed = scan.parse_doc(
        "ROADMAP.md",
        "# ROADMAP\nPR-TEST-001\n\n| ID | State |\n|---|---|\n| PR-TEST-002 | Ready |\n",
        "root",
        ".",
    )
    assert "PR-TEST-001" in parsed.ids["pr_declared"]
    assert "PR-TEST-002" in parsed.ids["pr_referenced"]


def test_parse_doc_ds_dt_pr_backlog_status() -> None:
    """Parse a Backlog Status section with DS, DT, and PR entry headings."""
    text = """# BACKLOG

## Backlog Status

### DS-FS-001: design spec

| Aspect | Detail |
|--------|--------|
| State | Ready |
| Updated | 2026-10-20 |

### DT-FS-002: technical design

| Aspect | Detail |
|--------|--------|
| State | In Progress |
| Updated | 2026-10-19 |

### PR-FS-003: pull request

| Aspect | Detail |
|--------|--------|
| State | Done |
| Updated | 2026-10-18 |
"""
    parsed = scan.parse_doc(
        "crates/filesystem/BACKLOG.md", text, "crates/filesystem", "crates/filesystem"
    )

    # All three entries should be recognized as task rows
    assert len(parsed.rows) == 3

    # Check DS entry
    ds_row = next(r for r in parsed.rows if r["id"] == "DS-FS-001")
    assert ds_row["state"] == "Ready"
    assert "DS-FS-001" in parsed.ids["ds_referenced"]

    # Check DT entry
    dt_row = next(r for r in parsed.rows if r["id"] == "DT-FS-002")
    assert dt_row["state"] == "In Progress"
    assert "DT-FS-002" in parsed.ids["dt_referenced"]

    # Check PR entry
    pr_row = next(r for r in parsed.rows if r["id"] == "PR-FS-003")
    assert pr_row["state"] == "Done"
    assert "PR-FS-003" in parsed.ids["pr_referenced"]

    # All declared
    assert "DS-FS-001" in parsed.ids["ds_declared"]
    assert "DT-FS-002" in parsed.ids["dt_declared"]
    assert "PR-FS-003" in parsed.ids["pr_declared"]
