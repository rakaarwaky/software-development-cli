"""Git worktree capability (AES capabilities layer).

Implements IWorktreeGitProtocol: wraps the stdlib ``git worktree
add/remove/list --porcelain`` subprocess calls. No Orca binary required.

The protocol ``git`` method accepts both the surface verbs (``git-cwd``)
and the orchestrator's internal sub-actions (``add``, ``remove``,
``list``) so the agent layer sequences git + manifest without reaching
into concrete capabilities.
"""

from __future__ import annotations

from shared.src.common.taxonomy_sdc_error import WorktreeUsageError
from shared.src.worktree.contract_worktree_protocol import IWorktreeGitProtocol
from shared.src.worktree.taxonomy_worktree_request import (
    WorktreeRequest,
    WorktreeResult,
)
from shared.src.worktree.utility_worktree_helper import (
    current_branch,
    git_toplevel,
    git_worktree_add,
    git_worktree_list,
    git_worktree_remove,
    repo_slug_from_path,
)

# ─── Block 1: Module Declaration ───────────────────────────────────────


class CapabilitiesWorktreeGit(IWorktreeGitProtocol):
    """Git worktree subprocess capability."""

    def __init__(self) -> None:
        pass

    # ─── Block 2: Module Contract ──────────────────────────────────────

    def git(self, request: WorktreeRequest) -> WorktreeResult:
        if request.action == "git-cwd":
            return self._git_cwd()
        if request.action == "add":
            git_worktree_add(
                request.path,
                branch=request.branch,
                base_branch=request.base_branch,
                force=request.force,
            )
            return WorktreeResult(payload={"path": request.path}, exit_code=0)
        if request.action == "remove":
            git_worktree_remove(request.path, force=request.force)
            return WorktreeResult(payload={"path": request.path}, exit_code=0)
        if request.action == "list":
            entries = git_worktree_list()
            return WorktreeResult(
                payload={"worktrees": entries, "count": len(entries)},
                exit_code=0,
            )
        raise WorktreeUsageError(
            f"worktree git: unsupported action {request.action!r}"
        )

    # ─── Block 3: Module Helpers ───────────────────────────────────────

    def _git_cwd(self) -> WorktreeResult:
        toplevel = git_toplevel()
        return WorktreeResult(
            payload={
                "toplevel": toplevel,
                "repo": repo_slug_from_path(toplevel),
                "branch": current_branch(),
            },
            exit_code=0,
        )

    def __repr__(self) -> str:
        return "CapabilitiesWorktreeGit()"