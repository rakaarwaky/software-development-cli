"""Issue-domain request/response VOs (AES taxonomy layer).

Pure-data VOs for the issue-worker contract. The CLI surface builds an
``IssueRequest`` from argv; the capability returns an ``IssueResult``.

Two user-facing subcommands:
- ``scan``: ``--path`` is the AES repo root (cwd when empty); every
  artifact path is auto-derived via ``IssueContext``.
- ``open``: ``--path`` is the LLM-written issue.json file under
  ``$HOME/develop/<repo>/issue-worker/<run-id>/``; the capability
  validates structure and calls ``gh issue create``.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

#: The issue-worker pipeline actions. ``scan`` and ``open`` are the
#: user-facing subcommands.
ISSUE_ACTIONS: tuple[str, ...] = (
    "scan",
    "open",
)


@dataclass(frozen=True)
class IssueRequest:
    """Request dispatched to the issue capability.

    ``action`` is ``scan`` or ``open``. For ``scan``, ``path`` is the
    AES repo root (cwd when empty). For ``open``, ``path`` is the
    issue.json file path written by the LLM agent.
    """

    action: str = "scan"
    path: str = ""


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
    (scan PR-grouped JSON, or the open result with created issue URLs).
    ``exit_code`` is the process exit code the surface returns.
    """

    payload: dict[str, Any] = field(default_factory=dict)
    exit_code: int = 0
    message: str = ""
