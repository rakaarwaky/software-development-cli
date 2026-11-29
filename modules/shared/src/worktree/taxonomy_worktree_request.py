"""Worktree-domain request/response VOs (AES taxonomy layer).

Pure-data VOs for the native worktree capability. The CLI surface builds
a ``WorktreeRequest`` from argv; the capability returns a
``WorktreeResult``. The payload is the JSON document each verb emits
(create / rm / ls / ensure / git-cwd), kept as an opaque dict so the
surface stays a thin translator.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

#: The worktree verbs dispatched by the surface.
WORKTREE_ACTIONS: tuple[str, ...] = (
    "create",
    "rm",
    "ls",
    "ensure",
    "git-cwd",
)


@dataclass(frozen=True)
class WorktreeRequest:
    """Request dispatched to the worktree capability.

    ``action`` is one of ``create``, ``rm``, ``ls``, ``ensure``,
    ``git-cwd``. The remaining fields mirror the CLI flags; unused
    fields stay at their defaults for a given action.
    """

    action: str = "ls"
    repo: str = ""
    name: str = ""
    path: str = ""
    base_branch: str = ""
    branch: str = ""
    parent: str = ""
    no_parent: bool = False
    force: bool = False
    worktree_id: str = ""
    status: str = ""
    json: bool = False


@dataclass(frozen=True)
class WorktreeResult:
    """Result returned by the worktree capability.

    ``payload`` is the JSON-serialisable document the verb produced
    (the manifest for create/ensure, the listing for ls, the removed
    manifest for rm, or the current working-tree paths for git-cwd).
    ``exit_code`` is the process exit code the surface returns.
    """

    payload: dict[str, Any] = field(default_factory=dict)
    exit_code: int = 0
    message: str = ""