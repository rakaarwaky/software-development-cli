"""Worktree agent orchestrator (AES agent layer).

Routes worktree requests to the owning capability by action. The
capabilities capability coordinates the git and manifest seams for the
composite verbs (create / rm / ensure / ls); the agent is pure
dispatch over the injected contract seams.
"""

from __future__ import annotations

from shared.src.taxonomy_sdc_error import WorktreeUsageError
from worktree.src.contract_worktree_aggregate import IWorktreeAggregate
from worktree.src.contract_worktree_protocol import (
    ICapabilitiesProtocol,
    IWorktreeGitProtocol,
)
from worktree.src.taxonomy_worktree_request import (
    WorktreeRequest,
    WorktreeResult,
)


_CREATE_ACTION = "create"
_RM_ACTION = "rm"
_LS_ACTION = "ls"
_ENSURE_ACTION = "ensure"
_GIT_CWD_ACTION = "git-cwd"

# ─── Block 1: Module Declaration ───────────────────────────────────────


class WorktreeAgent(IWorktreeAggregate):
    """Agent orchestrator for the worktree feature.

    Routes each worktree request to the owning capability seam. The
    capabilities and git capabilities are injected; the orchestrator
    dispatches to them without holding local state.
    """

    def __init__(
        self,
        git_cap: IWorktreeGitProtocol,
        capabilities: ICapabilitiesProtocol,
    ) -> None:
        self._git = git_cap
        self._capabilities = capabilities

    # ─── Block 2: Module Contract ──────────────────────────────────────

    def execute(self, request: WorktreeRequest) -> WorktreeResult:
        if request.action == _CREATE_ACTION:
            return self._capabilities.create(request)
        if request.action == _RM_ACTION:
            return self._capabilities.remove(request)
        if request.action == _LS_ACTION:
            return self._capabilities.ls(request)
        if request.action == _ENSURE_ACTION:
            return self._capabilities.ensure(request)
        if request.action == _GIT_CWD_ACTION:
            return self._git.git(request)
        raise WorktreeUsageError(
            f"worktree: unknown action {request.action!r}; expected one of "
            f"create, rm, ls, ensure, git-cwd"
        )

    # ─── Block 3: Module Helpers ───────────────────────────────────────

    @classmethod
    def create(
        cls,
        git_cap: IWorktreeGitProtocol,
        capabilities: ICapabilitiesProtocol,
    ) -> WorktreeAgent:
        return cls(git_cap=git_cap, capabilities=capabilities)

    def __repr__(self) -> str:
        return "WorktreeAgent()"
