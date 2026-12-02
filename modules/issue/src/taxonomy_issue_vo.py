"""Issue-domain data VOs (AES taxonomy layer).

Typed data shapes shared by the issue-worker pipeline: scan parse
results, ledger rows, and invariant violations. Pure data, no I/O.
"""

from __future__ import annotations

from typing import Any, NamedTuple, TypedDict


class DocIds(TypedDict):
    fr_declared: list[str]
    fr_referenced: list[str]
    ds_declared: list[str]
    ds_referenced: list[str]
    dt_declared: list[str]
    dt_referenced: list[str]
    pr_declared: list[str]
    pr_referenced: list[str]


Row = dict[str, Any]


class ParsedDoc(NamedTuple):
    rows: list[Row]
    ids: DocIds
    rollups: list[dict[str, str]]
    doc_state: str | None
    warnings: list[str]


class ScanDoc(TypedDict):
    doc: str
    rows: list[Row]
    warning: str | None


class Proof(TypedDict):
    """The ``proof`` object in a ledger entry."""

    verdict: str
    evidence: str


class LedgerEntry(TypedDict):
    """One JSONL ledger row (SKILL.md Step 6 schema).

    ``class`` is a Python keyword; the field is named ``class_`` here and
    mapped to the JSON key ``class``.
    """

    run: str
    row: str
    doc: str
    feature: str
    fr: list[str]
    id: list[str]
    state: str
    priority: str
    class_: str
    proof: Proof
    closing_condition: str
    issue: int
    action: str


class InvariantViolation(NamedTuple):
    """A single violation found by the invariant engine.

    ``field`` is the ledger field (or ``ledger`` / ``--gh`` when the check
    is on the ledger line itself or the network liveness check); ``message``
    is a human-readable explanation; ``row_id`` identifies the row.
    """

    field: str
    message: str
    row_id: str
