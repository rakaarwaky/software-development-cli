"""Issue-domain request/response VOs (AES taxonomy layer).

Pure-data VOs for the issue-worker contract. The CLI surface builds an
``IssueRequest`` from argv; the capability returns an ``IssueResult``.
The user-facing surface is one ``--path`` flag: every artifact path is
auto-derived from the repo root via ``IssueContext`` (the capability's
internal helper), so the request carries only the pipeline action, the
repo root, and the one behavioral toggle ``run`` exposes (``dry_run``).
The payload is the JSON document produced by each pipeline step
(scan / classify / run / validate / verify / cache / ledger), kept as an
opaque dict so the surface stays a thin translator.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

#: The issue-worker pipeline actions. ``scan`` / ``run`` / ``validate`` /
#: ``cache`` / ``ledger`` are the user-facing subcommands; ``classify``
#: and ``verify`` are internal steps the ``run`` driver folds in.
ISSUE_ACTIONS: tuple[str, ...] = (
    "scan",
    "run",
    "validate",
    "cache",
    "ledger",
)


@dataclass(frozen=True)
class IssueRequest:
    """Request dispatched to the issue capability.

    ``action`` is one of ``scan``, ``run``, ``validate``, ``cache``,
    ``ledger``. ``path`` is the AES repo root (cwd when empty); every
    other artifact path is derived from it internally. ``dry_run`` is the
    only behavioral toggle, meaningful for ``run``.
    """

    action: str = "scan"
    path: str = ""
    dry_run: bool = False


@dataclass(frozen=True)
class IssueContext:
    """All artifact paths for one ``sdc issue`` invocation, derived from one repo root.

    Each invocation gets its own isolated ``artifact_dir``
    (``~/develop/<repo>/issue-worker/<run-id>/``) so a single run's
    artifacts never mix with a later run's. The ``run_id`` is generated
    once per top-level call and shared by every subcommand in that call.
    """

    repo_root: Path
    run_id: str
    artifact_dir: Path
    discovery: Path
    scan_out: Path
    classify_out: Path
    ledger: Path
    report: Path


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
