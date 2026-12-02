"""Unit tests for verify.py zero-trust Done-row verification.

Uses the repo-local import shim so pytest (run from the repo root) can
import the verify capability; see ``test_classify.py`` for the
same pattern. No network is used.
"""

from __future__ import annotations

from typing import Any

from issue.src import utility_issue_verify as verify


def _scan(rows: list[dict[str, Any]]) -> dict[str, Any]:
    return {"rows": rows}


# --- Existing Python-language tests (kept) ---


def test_python_all_three_proofs_confirmed() -> None:
    scan = _scan(
        [
            {
                "id": "FR-X-001",
                "state": "Done",
                "feature": "modules/x",
                "source_doc": "modules/x/BACKLOG.md",
                "actual_condition": (
                    "Gate: `python3 -m pytest modules/x/tests -q` -> 3 passed at `abc1234`"
                ),
            }
        ]
    )
    doc = verify.verify_scan(scan)
    assert doc["confirmed"] == ["FR-X-001"]
    assert doc["unverified"] == []
    assert doc["verdicts"][0]["verdict"] == "skip"
    assert doc["verdicts"][0]["proofs"]["complete"] is True


def test_python_missing_commit_is_unverified() -> None:
    scan = _scan(
        [
            {
                "id": "FR-X-002",
                "state": "Done",
                "feature": "modules/x",
                "actual_condition": "Gate: `python3 -m pytest modules/x/tests -q` -> 3 passed",
            }
        ]
    )
    doc = verify.verify_scan(scan)
    assert doc["unverified"] == ["FR-X-002"]
    assert doc["verdicts"][0]["verdict"] == "unverified"
    assert doc["verdicts"][0]["proofs"]["commit"] is None


def test_missing_command_is_unverified() -> None:
    scan = _scan(
        [
            {
                "id": "FR-X-003",
                "state": "Done",
                "feature": "modules/x",
                "actual_condition": "3 passed at `abc1234`",
            }
        ]
    )
    doc = verify.verify_scan(scan)
    assert doc["unverified"] == ["FR-X-003"]
    assert doc["verdicts"][0]["proofs"]["command"] is None


def test_non_done_rows_are_not_checked() -> None:
    scan = _scan(
        [
            {"id": "FR-X-004", "state": "In Progress", "feature": "modules/x"},
            {"id": "FR-X-005", "state": "Ready", "feature": "modules/x"},
        ]
    )
    doc = verify.verify_scan(scan)
    assert doc["verdicts"] == []
    assert doc["confirmed"] == []
    assert doc["unverified"] == []


def test_apply_to_classified_rewrites_done_rows() -> None:
    scan = _scan(
        [
            {
                "id": "FR-X-001",
                "state": "Done",
                "feature": "modules/x",
                "actual_condition": "`python3 -m pytest x -q` -> 1 passed at `abc1234`",
            },
            {
                "id": "FR-X-002",
                "state": "Done",
                "feature": "modules/x",
                "actual_condition": "no evidence here",
            },
            {"id": "FR-X-003", "state": "In Progress", "feature": "modules/x"},
        ]
    )
    classified = {
        "rows": [
            {"row_id": "FR-X-001", "classification": "proof_demand"},
            {"row_id": "FR-X-002", "classification": "proof_demand"},
            {"row_id": "FR-X-003", "classification": "incomplete"},
        ]
    }
    verdict_doc = verify.verify_scan(scan)
    merged = verify._apply_to_classified(classified, verdict_doc)
    by_id = {r["row_id"]: r for r in merged["rows"]}
    assert by_id["FR-X-001"]["classification"] == "skip"
    assert by_id["FR-X-002"]["classification"] == "unverified"
    assert by_id["FR-X-003"]["classification"] == "incomplete"


# --- Rust-language proof patterns ---


def test_rust_cargo_nextest_all_proofs_confirmed() -> None:
    """A real lint-arwaky gate line with cargo nextest, commit SHA, and pass count."""
    scan = _scan(
        [
            {
                "id": "FR-AutoFix-001",
                "state": "Done",
                "feature": "crates/auto-fix",
                "actual_condition": (
                    "Gate: `CARGO_INCREMENTAL=0 cargo nextest run --workspace --lib --tests` "
                    "-> Tests job passed at `e6cb89989215f435141aa68992a71dce44bc243c` "
                    "(CI run 45261257668, 2026-11-23). 2760 passed, 0 skipped."
                ),
            }
        ]
    )
    doc = verify.verify_scan(scan)
    assert doc["confirmed"] == ["FR-AutoFix-001"], f"unexpected: {doc}"
    v = doc["verdicts"][0]
    assert v["verdict"] == "skip"
    assert v["proofs"]["complete"] is True
    # command must be a cargo invocation
    assert "cargo" in (v["proofs"]["command"] or ""), (
        f"command proof missing cargo: {v['proofs']['command']!r}"
    )
    assert v["proofs"]["commit"] == "e6cb89989215f435141aa68992a71dce44bc243c"
    # result matched something
    assert v["proofs"]["result"] is not None


def test_rust_cargo_test_with_0_failures() -> None:
    scan = _scan(
        [
            {
                "id": "FR-RUST-002",
                "state": "Done",
                "feature": "crates/foo",
                "actual_condition": (
                    "Gate: `cargo test -p foo --lib --tests` -> 47 passed, 0 failed, "
                    "at `a09244f1` (2026-09-29)."
                ),
            }
        ]
    )
    doc = verify.verify_scan(scan)
    assert doc["confirmed"] == ["FR-RUST-002"], f"unexpected: {doc}"


def test_rust_cargo_test_result_line_ok() -> None:
    """test result: ok style from cargo test output."""
    scan = _scan(
        [
            {
                "id": "FR-RUST-003",
                "state": "Done",
                "feature": "crates/bar",
                "actual_condition": (
                    "Gate: `cargo test` -> test result: ok. 12 passed; 0 failed; 0 ignored. "
                    "at `deadbeef`"
                ),
            }
        ]
    )
    doc = verify.verify_scan(scan)
    assert doc["confirmed"] == ["FR-RUST-003"], f"unexpected: {doc}"


def test_rust_missing_commit_is_unverified() -> None:
    scan = _scan(
        [
            {
                "id": "FR-RUST-004",
                "state": "Done",
                "feature": "crates/foo",
                "actual_condition": "Gate: `cargo test` -> 12 passed, 0 failed.",
            }
        ]
    )
    doc = verify.verify_scan(scan)
    assert doc["unverified"] == ["FR-RUST-004"]
    assert doc["verdicts"][0]["proofs"]["commit"] is None


def test_rust_rustc_compiles_confirmed() -> None:
    """rustc as a verification command."""
    scan = _scan(
        [
            {
                "id": "FR-RUST-005",
                "state": "Done",
                "feature": "crates/baz",
                "actual_condition": (
                    "Gate: `rustc --edition 2021 main.rs` -> exit 0. at `cafebabe`"
                ),
            }
        ]
    )
    doc = verify.verify_scan(scan)
    assert doc["confirmed"] == ["FR-RUST-005"], f"unexpected: {doc}"


# --- TypeScript / Node / Deno proof patterns ---


def test_ts_node_test_confirmed() -> None:
    scan = _scan(
        [
            {
                "id": "FR-TS-001",
                "state": "Done",
                "feature": "packages/web",
                "actual_condition": (
                    "Gate: `node --test test/foo.test.js` -> 197 passed, 0 failed "
                    "at `1234567`"
                ),
            }
        ]
    )
    doc = verify.verify_scan(scan)
    assert doc["confirmed"] == ["FR-TS-001"], f"unexpected: {doc}"


def test_ts_vitest_confirmed() -> None:
    scan = _scan(
        [
            {
                "id": "FR-TS-002",
                "state": "Done",
                "feature": "packages/api",
                "actual_condition": (
                    "Gate: `npx vitest run --reporter=dot` -> 125 passed, 10 skipped "
                    "at `abcdef0`"
                ),
            }
        ]
    )
    doc = verify.verify_scan(scan)
    assert doc["confirmed"] == ["FR-TS-002"], f"unexpected: {doc}"


def test_ts_jest_confirmed() -> None:
    scan = _scan(
        [
            {
                "id": "FR-TS-003",
                "state": "Done",
                "feature": "packages/worker",
                "actual_condition": (
                    "Gate: `npx jest --ci` -> All tests passed (42). at `deadf00d`"
                ),
            }
        ]
    )
    doc = verify.verify_scan(scan)
    assert doc["confirmed"] == ["FR-TS-003"], f"unexpected: {doc}"


def test_ts_deno_test_confirmed() -> None:
    scan = _scan(
        [
            {
                "id": "FR-TS-004",
                "state": "Done",
                "feature": "packages/deno-svc",
                "actual_condition": (
                    "Gate: `deno test` -> 30 passed, 0 failed at `beef4242`"
                ),
            }
        ]
    )
    doc = verify.verify_scan(scan)
    assert doc["confirmed"] == ["FR-TS-004"], f"unexpected: {doc}"


def test_ts_pnpm_confirmed() -> None:
    scan = _scan(
        [
            {
                "id": "FR-TS-005",
                "state": "Done",
                "feature": "packages/cli",
                "actual_condition": (
                    "Gate: `pnpm test` -> 55 passed, 0 failed at `cafebabe`"
                ),
            }
        ]
    )
    doc = verify.verify_scan(scan)
    assert doc["confirmed"] == ["FR-TS-005"], f"unexpected: {doc}"


def test_ts_bun_test_confirmed() -> None:
    scan = _scan(
        [
            {
                "id": "FR-TS-006",
                "state": "Done",
                "feature": "packages/bun-svc",
                "actual_condition": (
                    "Gate: `bun test` -> 18 passed, 0 failed at `1234567`"
                ),
            }
        ]
    )
    doc = verify.verify_scan(scan)
    assert doc["confirmed"] == ["FR-TS-006"], f"unexpected: {doc}"


def test_ts_missing_commit_is_unverified() -> None:
    scan = _scan(
        [
            {
                "id": "FR-TS-007",
                "state": "Done",
                "feature": "packages/web",
                "actual_condition": "Gate: `node --test` -> 10 passed.",
            }
        ]
    )
    doc = verify.verify_scan(scan)
    assert doc["unverified"] == ["FR-TS-007"]


# --- Edge cases across languages ---


def test_lint_arwaky_cli_gate_still_recognised() -> None:
    scan = _scan(
        [
            {
                "id": "FR-CL-001",
                "state": "Done",
                "feature": "modules/cl",
                "actual_condition": (
                    "Gate: `lint-arwaky-cli scan .` -> 0 violations, exit 0 "
                    "at `a1b2c3d`"
                ),
            }
        ]
    )
    doc = verify.verify_scan(scan)
    assert doc["confirmed"] == ["FR-CL-001"], f"unexpected: {doc}"


def test_pytest_short_form_confirmed() -> None:
    """Bare `pytest` invocation (not `python3 -m pytest`)."""
    scan = _scan(
        [
            {
                "id": "FR-PY-002",
                "state": "Done",
                "feature": "modules/py",
                "actual_condition": (
                    "Gate: `pytest tests/ -q` -> 94 passed at `999aaaa`"
                ),
            }
        ]
    )
    doc = verify.verify_scan(scan)
    assert doc["confirmed"] == ["FR-PY-002"], f"unexpected: {doc}"


def test_tox_gate_confirmed() -> None:
    scan = _scan(
        [
            {
                "id": "FR-PY-003",
                "state": "Done",
                "feature": "modules/py",
                "actual_condition": "Gate: `tox -e py311` -> exit 0 at `bb11cc22`",
            }
        ]
    )
    doc = verify.verify_scan(scan)
    assert doc["confirmed"] == ["FR-PY-003"], f"unexpected: {doc}"


def test_cargo_test_result_line_with_0_failures() -> None:
    """The exact shape cargo test prints: `test result: ok. 12 passed; 0 failed`."""
    scan = _scan(
        [
            {
                "id": "FR-RUST-006",
                "state": "Done",
                "feature": "crates/quux",
                "actual_condition": (
                    "Gate: `cargo test -p quux` -> test result: ok. 12 passed; 0 failed; "
                    "0 ignored at `f0f0f0f`"
                ),
            }
        ]
    )
    doc = verify.verify_scan(scan)
    assert doc["confirmed"] == ["FR-RUST-006"], f"unexpected: {doc}"


def test_npx_jest_all_tests_passed() -> None:
    scan = _scan(
        [
            {
                "id": "FR-TS-008",
                "state": "Done",
                "feature": "packages/jest-svc",
                "actual_condition": (
                    "Gate: `npx jest` -> All tests passed. at `aabbccd`"
                ),
            }
        ]
    )
    doc = verify.verify_scan(scan)
    assert doc["confirmed"] == ["FR-TS-008"], f"unexpected: {doc}"
