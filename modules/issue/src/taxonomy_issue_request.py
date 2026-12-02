"""Issue-domain request/response VOs (AES taxonomy layer).

Pure-data VOs for the issue-worker contract. The CLI surface builds an
``IssueRequest`` from argv; the capability returns an ``IssueResult``.
The payload is the JSON document produced by each pipeline step
(scan / classify / run / validate / verify / cache / ledger), kept as an
opaque dict so the surface stays a thin translator.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

#: The issue-worker pipeline actions dispatched by the surface.
ISSUE_ACTIONS: tuple[str, ...] = (
    "scan",
    "classify",
    "run",
    "validate",
    "verify",
    "cache",
    "ledger",
)


@dataclass(frozen=True)
class IssueRequest:
    """Request dispatched to the issue capability.

    ``action`` is one of ``scan``, ``classify``, ``run``, ``validate``,
    ``verify``, ``cache``, ``ledger``. The remaining fields mirror the
    underlying script flags; unused fields stay at their defaults for a
    given action.
    """

    action: str = "scan"
    repo_root: str = ""
    discovery: str = ""
    features: list[str] = field(default_factory=list)
    scan_out: str = ""
    classify_out: str = ""
    out: str = ""
    trust_mode: str = "no-trust"
    today: str = ""
    dry_run: bool = False
    ledger: str = ""
    report: str = ""
    gh: bool = False
    refresh: bool = False


@dataclass(frozen=True)
class IssueResult:
    """Result returned by the issue capability.

    ``payload`` is the JSON-serialisable document the step produced
    (ScanOutput, ClassifyOutput, run report, validate report, verdict
    document, extended feature_schema, or a ledger read-back).
    ``exit_code`` is the process exit code the surface returns.
    """

    payload: dict[str, Any] = field(default_factory=dict)
    exit_code: int = 0
    message: str = ""
