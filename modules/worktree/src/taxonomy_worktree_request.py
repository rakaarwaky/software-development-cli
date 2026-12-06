"""Worktree-domain request/response VOs (AES taxonomy layer).

Pure-data VOs for the native worktree capability. The CLI surface builds
a ``WorktreeRequest`` from argv; the capability returns a
``WorktreeResult``. The payload is the JSON document each verb emits
(create / rm / ls), kept as an opaque dict so the surface stays a thin
translator.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

#: The worktree verbs dispatched by the surface.
WORKTREE_ACTIONS: tuple[str, ...] = (
    "create",
    "rm",
    "ls",
)


@dataclass(frozen=True)
class WorktreeRequest:
    """Request dispatched to the worktree capability.

    ``action`` is one of ``create``, ``rm``, ``ls``. The remaining
    fields mirror the CLI flags; unused fields stay at their defaults
    for a given action.
    """

    action: str = "ls"
    repo: str = ""
    name: str = ""
    path: str = ""
    base_branch: str = ""
    branch: str = ""
    parent: str = ""
    # Defaults to True (destructive force-remove); force=False opts into a
    # dirty-check that refuses to remove a worktree with uncommitted changes.
    force: bool = True
    status: str = ""


@dataclass(frozen=True)
class WorktreeResult:
    """Result returned by the worktree capability.

    ``payload`` is the JSON-serialisable document the verb produced
    (the manifest for create, the listing for ls, or the removed
    manifest for rm).
    ``exit_code`` is the process exit code the surface returns.
    """

    payload: dict[str, Any] = field(default_factory=dict)
    exit_code: int = 0
    message: str = ""
