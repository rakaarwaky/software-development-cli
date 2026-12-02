from __future__ import annotations

import json
from pathlib import Path
from typing import Any, cast

import pytest

REPO_ROOT = Path(__file__).resolve().parent / "fixtures" / "sample_repo"


from issue.src import utility_issue_classify as classify
from issue.src import utility_issue_scan as scan

# A fixed reference date so staleness assertions are deterministic.
TODAY = "2026-10-25"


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


def _scan() -> dict[str, Any]:
    discovery = _discovery()
    disc_path = REPO_ROOT / "test-discovery.json"
    disc_path.write_text(discovery, encoding="utf-8")
    try:
        return scan.run_scan(str(REPO_ROOT), str(disc_path))
    finally:
        disc_path.unlink(missing_ok=True)


def test_rows_without_next_action_key_classify_by_state() -> None:
    # aes-docs Aspect/Detail entry rows carry no ``next_action`` key at all
    # (the column does not exist), so Engine Fix 1's skip rule — which fires
    # on an *empty* cell when the column exists — must not fire. State alone
    # decides: incomplete stays open, Done is still a trust-mode claim.
    def classify_state(state: str, trust: str = "no-trust") -> str:
        sc = {
            "rows": [
                {
                    "id": "FR-FEAT-001",
                    "feature": "modules/featurename",
                    "state": state,
                    "source_doc": "modules/featurename/BACKLOG.md",
                    "updated": "2026-10-20",
                }
            ],
            "fr_groups": {},
            "rollups": [],
        }
        rows = cast(
            list[dict[str, Any]],
            classify.classify_scan(sc, trust_mode=trust, today=TODAY)["rows"],
        )
        return cast(str, rows[0]["classification"])

    assert classify_state("In Progress") == "incomplete"
    assert classify_state("Ready") == "incomplete"
    assert classify_state("In Review") == "incomplete"
    assert classify_state("Done", "no-trust") == "proof_demand"
    assert classify_state("Done", "trust") == "skip"


def test_done_row_no_trust_is_proof_demand() -> None:
    # A Done row in no-trust mode with no next_action key → proof_demand.
    done_row = {
        "id": "FR-FEAT-002",
        "feature": "modules/featurename",
        "state": "Done",
        "source_doc": "modules/featurename/BACKLOG.md",
        "updated": "2026-09-01",
    }
    sc2 = {"rows": [done_row], "fr": {}, "rollup_row": ""}
    result2 = classify.classify_scan(sc2, trust_mode="no-trust", today=TODAY)
    assert result2["rows"][0]["classification"] == "proof_demand"
    assert result2["rows"][0]["closing_condition"] is None


def test_done_row_trust_is_skip() -> None:
    done_row = {
        "id": "FR-FEAT-002",
        "feature": "modules/featurename",
        "state": "Done",
        "source_doc": "modules/featurename/BACKLOG.md",
        "updated": "2026-09-01",
    }
    sc2 = {"rows": [done_row], "fr": {}, "rollup_row": ""}
    result2 = classify.classify_scan(sc2, trust_mode="trust", today=TODAY)
    assert result2["rows"][0]["classification"] == "skip"


def test_incomplete_states() -> None:
    # A Ready row with a pending Next Action → next_action_pending.
    row = {
        "id": "FR-FEAT-001",
        "feature": "modules/featurename",
        "state": "Ready",
        "next_action": "spec the pipeline",
        "source_doc": "modules/featurename/BACKLOG.md",
        "updated": "2026-10-20",
    }
    sc = {"rows": [row], "fr": {}, "rollup_row": ""}
    result = classify.classify_scan(sc, trust_mode="no-trust", today=TODAY)
    assert result["rows"][0]["classification"] == "next_action_pending"

    # Empty Next Action cell → the skip rule (empty cell is skipped) beats
    # the incomplete-state rule.
    row2 = {
        "id": "FR-FEAT-001",
        "feature": "modules/featurename",
        "state": "Ready",
        "next_action": "",
        "source_doc": "modules/featurename/BACKLOG.md",
        "updated": "2026-10-20",
    }
    sc2 = {"rows": [row2], "fr": {}, "rollup_row": ""}
    result2 = classify.classify_scan(sc2, trust_mode="no-trust", today=TODAY)
    assert result2["rows"][0]["classification"] == "skip_next_action"

    # In Review row with a pending Next Action → next_action_pending.
    row3 = {
        "id": "DS-SURF-001",
        "feature": "modules/surfacename",
        "state": "In Review",
        "next_action": "merge PR #42",
        "source_doc": "modules/surfacename/BACKLOG.md",
        "updated": "2026-10-20",
    }
    sc3 = {"rows": [row3], "fr": {}, "rollup_row": ""}
    result3 = classify.classify_scan(sc3, trust_mode="no-trust", today=TODAY)
    assert result3["rows"][0]["classification"] == "next_action_pending"

    # Effective state is the worst state in the feature's row group.
    sc_copy = {
        "rows": [
            {
                "id": "FR-FEAT-001",
                "feature": "modules/featurename",
                "state": "In Progress",
                "next_action": "x",
                "source_doc": "modules/featurename/BACKLOG.md",
                "updated": "2026-10-20",
            },
            {
                "id": "FR-FEAT-002",
                "feature": "modules/featurename",
                "state": "Done",
                "next_action": "none",
                "source_doc": "modules/featurename/BACKLOG.md",
                "updated": "2026-09-01",
            },
        ],
        "fr": {},
        "rollup_row": "",
    }
    result4 = classify.classify_scan(sc_copy, trust_mode="no-trust", today=TODAY)
    assert result4["rows"][0]["effective_state"] == "In Progress"
    assert result4["rows"][1]["effective_state"] == "In Progress"


def test_staleness_flag() -> None:
    # FR-FEAT-002 in modules/featurename updated 2026-09-01, reference date 2026-10-25 → 54 days > 14.
    sc = _scan()
    result = classify.classify_scan(sc, trust_mode="no-trust", today=TODAY)
    by_id = {r["row_id"]: r for r in result["rows"]}
    assert by_id["FR-FEAT-002"]["staleness_flag"] is True
    assert by_id["FR-FEAT-001"]["staleness_flag"] is False
    flagged = {f["row_id"] for f in result["staleness_flags"]}
    assert "FR-FEAT-002" in flagged
    assert "FR-FEAT-001" not in flagged


def test_staleness_boundary_14_days() -> None:
    # STALENESS_DAYS=14: exactly 14 days old is NOT stale; 15 days is.
    def _row(updated: str) -> dict[str, Any]:
        return {
            "id": "X-1",
            "feature": "f",
            "state": "Ready",
            "next_action": "",
            "source_doc": "f/BACKLOG.md",
            "updated": updated,
        }

    sc14 = {"rows": [_row("2026-10-11")], "fr": {}, "rollup_row": ""}
    assert (
        classify.classify_scan(sc14, trust_mode="no-trust", today=TODAY)["rows"][0][
            "staleness_flag"
        ]
        is False
    )
    sc15 = {"rows": [_row("2026-10-10")], "fr": {}, "rollup_row": ""}
    assert (
        classify.classify_scan(sc15, trust_mode="no-trust", today=TODAY)["rows"][0][
            "staleness_flag"
        ]
        is True
    )


def test_today_is_validated() -> None:
    # A malformed --today is a clear error, not a silent (1970, 1, 1)
    # fallback or a deep ValueError.
    with pytest.raises(SystemExit) as exc_info:
        classify.classify_scan({"rows": []}, trust_mode="no-trust", today="garbage")
    assert "invalid --today" in str(exc_info.value)
    with pytest.raises(SystemExit) as exc_info2:
        classify.classify_scan({"rows": []}, trust_mode="no-trust", today="2026-02-30")
    assert "invalid --today" in str(exc_info2.value)
    # A valid date works.
    result = classify.classify_scan(
        {"rows": [], "fr": {}, "rollup_row": ""},
        trust_mode="no-trust",
        today="2026-10-25",
    )
    assert result["rows"] == []


def test_non_string_row_cells_coerce_to_empty() -> None:
    # A JSON null next_action must not crash the run; it coerces to the
    # skip path (empty cell) instead of an AttributeError traceback.
    sc = {
        "rows": [
            {
                "id": "X-1",
                "feature": "w",
                "state": "Ready",
                "next_action": None,
                "source_doc": "w/BACKLOG.md",
                "updated": None,
            },
        ],
        "fr": {},
        "rollup_row": "",
    }
    result = classify.classify_scan(sc, trust_mode="no-trust", today=TODAY)
    assert result["rows"][0]["classification"] == "skip_next_action"
    assert result["rows"][0]["staleness_flag"] is False


def test_fr_orphan_flags() -> None:
    sc = _scan()
    # Hand-built: a feature declares an FR that no row references →
    # declared-not-referenced orphan.
    sc2 = dict(sc)
    sc2["fr_groups"] = {
        "modules/featurename": {
            "fr_declared": ["FR-FEAT-001", "FR-FEAT-005"],
            "fr_referenced": ["FR-FEAT-001"],
            "ds_declared": [],
            "ds_referenced": [],
            "dt_declared": [],
            "dt_referenced": [],
            "pr_declared": [],
            "pr_referenced": [],
        },
    }
    result = classify.classify_scan(sc2, trust_mode="no-trust", today=TODAY)
    orphans = result["fr_orphans"]
    by_id = {o["id"]: o for o in orphans if o["feature"] == "modules/featurename"}
    assert by_id["FR-FEAT-005"]["direction"] == "declared-not-referenced"
    assert by_id["FR-FEAT-005"]["target_doc"] == "modules/featurename/BACKLOG.md"
    assert by_id["FR-FEAT-005"]["closing_condition"] is None

    # Referenced-not-declared direction: an FR cited by a row but declared
    # nowhere in the feature doc.
    sc3 = dict(sc)
    sc3["fr_groups"] = {
        "packages/featurename": {
            "fr_declared": ["FR-PKG-001"],
            "fr_referenced": ["FR-PKG-001", "FR-PKG-002"],
            "ds_declared": [],
            "ds_referenced": [],
            "dt_declared": [],
            "dt_referenced": [],
            "pr_declared": [],
            "pr_referenced": [],
        },
    }
    res3 = classify.classify_scan(sc3, trust_mode="no-trust", today=TODAY)
    ext_orphans = {
        o["id"]: o for o in res3["fr_orphans"] if o["feature"] == "packages/featurename"
    }
    assert ext_orphans["FR-PKG-002"]["direction"] == "referenced-not-declared"
    assert ext_orphans["FR-PKG-002"]["target_doc"] == "packages/featurename/BACKLOG.md"
    assert ext_orphans["FR-PKG-002"]["closing_condition"] is None

    # fr_groups is the sole FR input: a scan carrying only the flat `fr`
    # sets (no fr_groups key) yields no orphans.
    flat_fr = {
        "rows": [
            {
                "id": "W-1",
                "feature": "w",
                "state": "Ready",
                "next_action": "none",
                "source_doc": "w/BACKLOG.md",
                "updated": "2026-10-20",
            }
        ],
        "fr": {"fr_declared": ["FR-X-001"], "fr_referenced": []},
    }
    res2 = classify.classify_scan(flat_fr, trust_mode="no-trust", today=TODAY)
    assert res2["fr_orphans"] == []


def test_rollup_mismatch_flags() -> None:
    # scan.py emits per-feature claimed states via rollups; the mismatch
    # detector runs without any opt-in key injection.
    sc = _scan()
    result = classify.classify_scan(sc, trust_mode="no-trust", today=TODAY)
    # crates/shared claims Done and its backlog row DT-CRATE-001 is Done
    # → no mismatch.
    assert "crates/shared" not in {m["feature"] for m in result["rollup_mismatches"]}
    # crates/surfacename claims In Progress; its DS-CRATE-001 row is In
    # Progress → no mismatch.
    assert "crates/surfacename" not in {
        m["feature"] for m in result["rollup_mismatches"]
    }

    # Over-claim: roll-up claims Done while the backlog is still In
    # Progress → mismatch.
    sc2 = _scan()
    sc2["rollups"] = [{"feature": "modules/featurename", "claimed_state": "Done"}]
    result2 = classify.classify_scan(sc2, trust_mode="no-trust", today=TODAY)
    module_mismatches = [
        m for m in result2["rollup_mismatches"] if m["feature"] == "modules/featurename"
    ]
    assert len(module_mismatches) == 1
    mismatch = module_mismatches[0]
    assert mismatch["feature"] == "modules/featurename"
    assert mismatch["claimed"] == "Done"
    assert mismatch["effective"] == "In Progress"
    assert mismatch["verdict"] == "rollup_mismatch"
    assert mismatch["closing_condition"] is None

    # Symmetric under-claim: roll-up claims In Progress while every row is
    # Done → mismatch.
    sc3 = _scan()
    sc3["rows"] = [
        {
            "id": "FR-FEAT-001",
            "feature": "modules/featurename",
            "state": "Done",
            "next_action": "none",
            "source_doc": "modules/featurename/BACKLOG.md",
            "updated": "2026-10-20",
        },
    ]
    sc3["rollups"] = [
        {"feature": "modules/featurename", "claimed_state": "In Progress"}
    ]
    result3 = classify.classify_scan(sc3, trust_mode="no-trust", today=TODAY)
    mismatches3 = [
        m for m in result3["rollup_mismatches"] if m["feature"] == "modules/featurename"
    ]
    assert len(mismatches3) == 1
    assert mismatches3[0]["feature"] == "modules/featurename"
    assert mismatches3[0]["claimed"] == "In Progress"
    assert mismatches3[0]["effective"] == "Done"
    assert mismatches3[0]["verdict"] == "rollup_mismatch"


def test_rollup_feature_path_key_resolves_to_feature_rows() -> None:
    # Roll-up claims arrive in path form (`modules/<name>` from a Feature
    # Roll-up ID cell, `crates/<name>` from an aes-docs Backlog link) while
    # rows group under the bare feature name. Without normalization every
    # claim falls back to the Done default and real drift is masked.
    sc = _scan()
    sc["rollups"] = [{"feature": "modules/featurename", "claimed_state": "Done"}]
    result = classify.classify_scan(sc, trust_mode="no-trust", today=TODAY)
    mismatches = [
        m for m in result["rollup_mismatches"] if m["feature"] == "modules/featurename"
    ]
    assert len(mismatches) == 1
    assert mismatches[0]["feature"] == "modules/featurename"
    assert mismatches[0]["claimed"] == "Done"
    # modules/featurename's real worst state is In Progress, not the Done fallback.
    assert mismatches[0]["effective"] == "In Progress"


def test_next_action_pending_piped_test_command_stops_at_pipe() -> None:
    row = _classify_row(
        {
            "id": "W-1",
            "feature": "w",
            "state": "Ready",
            "next_action": (
                "add the gate; `python3 -m pytest w/tests -q | grep 3 passed` "
                'passes; then set row W-1 Next Action to "done" in w/BACKLOG.md.'
            ),
            "source_doc": "w/BACKLOG.md",
            "updated": "2026-10-20",
        }
    )
    # The test command is the command up to the first shell pipe; the
    # pipeline (`| grep …`) is not swallowed into the check string.
    assert row["next_action_check"]["test_command"] == "python3 -m pytest w/tests -q"
    assert row["closing_condition"] is not None
    assert "| grep" not in row["closing_condition"]


def test_next_action_pending_requires_backticked_test_path() -> None:
    # Backtick-quoted path → substituted into the check. The template
    # checks if the test_file already contains "/tests/" to avoid doubling.
    row = _classify_cell(
        "add test in `w/tests/test_x.py`; `python3 -m pytest w/tests -q` passes; "
        'then set row W-1 Next Action to "done" in w/BACKLOG.md.'
    )
    assert row["next_action_check"]["test_file"] == "w/tests/test_x.py"
    # With our fix, path already contains "/tests/" so it's not doubled.
    assert "exercised by w/tests/test_x.py" in row["closing_condition"]
    assert "exercised by w/tests/w/tests/" not in row["closing_condition"]
    # Prose path without backticks → the generic placeholder, not the path.
    row2 = _classify_cell(
        "add test in w/tests/test_x.py; `python3 -m pytest w/tests -q` passes; "
        'then set row W-1 Next Action to "done" in w/BACKLOG.md.'
    )
    assert row2["next_action_check"]["test_file"] is None
    assert "the feature's test file" in row2["closing_condition"]


def test_skip_next_action_emits_dash() -> None:
    sc = _scan()
    classify.classify_scan(sc, trust_mode="no-trust", today=TODAY)
    # Multi-word cell containing "none" is NOT skipped (Engine Fix 1).
    assert classify._is_skip_next_action("none") is True
    assert classify._is_skip_next_action("<skip>") is True
    assert classify._is_skip_next_action("None") is True
    assert classify._is_skip_next_action("") is True
    assert classify._is_skip_next_action("None — every row is Done") is False


def _classify_row(row: dict[str, Any]) -> dict[str, Any]:
    sc = {"rows": [row], "fr": {}, "rollup_row": ""}
    return cast(
        dict[str, Any],
        classify.classify_scan(sc, trust_mode="no-trust", today=TODAY)["rows"][0],
    )


def _classify_cell(cell: str) -> dict[str, Any]:
    sc = {
        "rows": [
            {
                "id": "W-1",
                "feature": "w",
                "state": "Ready",
                "next_action": cell,
                "source_doc": "w/BACKLOG.md",
                "updated": "2026-10-20",
            }
        ],
        "fr": {},
        "rollup_row": "",
    }
    return cast(
        dict[str, Any],
        classify.classify_scan(sc, trust_mode="no-trust", today=TODAY)["rows"][0],
    )


def test_ds_dt_pr_orphan_flags() -> None:
    sc = {
        "rows": [],
        "fr_groups": {
            "modules/featurename": {
                "fr_declared": ["FR-FEAT-001", "FR-FEAT-002"],
                "fr_referenced": ["FR-FEAT-001", "FR-FEAT-003"],
                "ds_declared": ["DS-FEAT-001", "DS-FEAT-002"],
                "ds_referenced": ["DS-FEAT-001", "DS-FEAT-003"],
                "dt_declared": ["DT-FEAT-001", "DT-FEAT-002"],
                "dt_referenced": ["DT-FEAT-001", "DT-FEAT-003"],
                "pr_declared": ["PR-FEAT-001", "PR-FEAT-002"],
                "pr_referenced": ["PR-FEAT-001", "PR-FEAT-003"],
            },
            "root": {
                "fr_declared": [],
                "fr_referenced": [],
                "ds_declared": [],
                "ds_referenced": [],
                "dt_declared": [],
                "dt_referenced": [],
                "pr_declared": ["PR-ROOT-001"],
                "pr_referenced": [],
            },
        },
        "rollups": [],
    }
    result = classify.classify_scan(sc, trust_mode="no-trust", today=TODAY)

    # Assert both directions for FR
    fr_declared_not_ref = [
        o for o in result["fr_orphans"] if o["direction"] == "declared-not-referenced"
    ]
    fr_ref_not_declared = [
        o for o in result["fr_orphans"] if o["direction"] == "referenced-not-declared"
    ]
    assert any(o["id"] == "FR-FEAT-002" for o in fr_declared_not_ref)
    assert any(o["id"] == "FR-FEAT-003" for o in fr_ref_not_declared)

    # Assert both directions for DS
    ds_declared_not_ref = [
        o for o in result["ds_orphans"] if o["direction"] == "declared-not-referenced"
    ]
    ds_ref_not_declared = [
        o for o in result["ds_orphans"] if o["direction"] == "referenced-not-declared"
    ]
    assert any(o["id"] == "DS-FEAT-002" for o in ds_declared_not_ref)
    assert any(o["id"] == "DS-FEAT-003" for o in ds_ref_not_declared)

    # Assert both directions for DT
    dt_declared_not_ref = [
        o for o in result["dt_orphans"] if o["direction"] == "declared-not-referenced"
    ]
    dt_ref_not_declared = [
        o for o in result["dt_orphans"] if o["direction"] == "referenced-not-declared"
    ]
    assert any(o["id"] == "DT-FEAT-002" for o in dt_declared_not_ref)
    assert any(o["id"] == "DT-FEAT-003" for o in dt_ref_not_declared)

    # Assert both directions for PR
    pr_declared_not_ref = [
        o for o in result["pr_orphans"] if o["direction"] == "declared-not-referenced"
    ]
    pr_ref_not_declared = [
        o for o in result["pr_orphans"] if o["direction"] == "referenced-not-declared"
    ]
    assert any(o["id"] == "PR-FEAT-002" for o in pr_declared_not_ref)
    assert any(o["id"] == "PR-FEAT-003" for o in pr_ref_not_declared)
    assert any(
        o["id"] == "PR-ROOT-001" and o["target_doc"] == "ROADMAP.md"
        for o in pr_declared_not_ref
    )


def test_classify_e2e_orphans_from_scan() -> None:
    scan_output = _scan()
    classified = classify.classify_scan(scan_output, trust_mode="no-trust", today=TODAY)
    # Roadmap Status PR entries now record as referenced, so they are NOT orphans.
    # If there are no other PR orphans, pr_orphans is empty (balanced).
    for o in classified["pr_orphans"]:
        assert o["target_doc"] == "ROADMAP.md"
        assert o["direction"] == "declared-not-referenced"
        assert o["id"] not in ("PR-PLATFORM-001", "PR-SURFACE-001"), (
            f"Roadmap Status entry {o['id']} should not be an orphan (now referenced)"
        )


def test_empty_backlog_rollup_mismatch() -> None:
    sc = {
        "rows": [],
        "fr_groups": {},
        "rollups": [{"feature": "modules/emptyfeat", "claimed_state": "In Progress"}],
    }
    # modules/emptyfeat is not in feature_rows -> feature_effective doesn't have it -> returns "Done" or "Empty"
    # Either way "In Progress" != effective -> mismatch
    result = classify.classify_scan(sc, trust_mode="no-trust", today=TODAY)
    assert len(result["rollup_mismatches"]) == 1
    assert result["rollup_mismatches"][0]["feature"] == "modules/emptyfeat"
    assert result["rollup_mismatches"][0]["claimed"] == "In Progress"
