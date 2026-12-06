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
