"""Worktree agent orchestrator (AES agent layer).

Routes worktree requests to the correct capability by action. ``create``
and ``ensure`` coordinate the git and manifest capabilities (add the
worktree, then persist the manifest); ``rm`` removes both; ``ls`` reads
the manifest catalog; ``git-cwd`` probes the current git working tree.
Pure dispatch over the injected contract seams.
"""

from __future__ import annotations

from shared.src.taxonomy_sdc_error import WorktreeUsageError
from shared.src.utility_sdc_common import repo_slug
from worktree.src.contract_worktree_aggregate import IWorktreeAggregate
from worktree.src.contract_worktree_protocol import (
    IWorktreeGitProtocol,
    IWorktreeManifestProtocol,
)
from worktree.src.taxonomy_worktree_request import (
    WorktreeRequest,
    WorktreeResult,
)
from worktree.src.utility_worktree_helper import (
    WORKTREE_MANIFEST_SUBDIR,
    manifest_path,
    worktree_root,
)

_CREATE_ACTION = "create"
_RM_ACTION = "rm"
_LS_ACTION = "ls"
_ENSURE_ACTION = "ensure"
_GIT_CWD_ACTION = "git-cwd"

# ─── Block 1: Module Declaration ───────────────────────────────────────


class WorktreeAgent(IWorktreeAggregate):
    """Agent orchestrator for the worktree feature.

    Routes each worktree request to the owning capability seam. The git
    and manifest capabilities are injected; the orchestrator sequences
    them for the composite verbs (create / rm / ensure).
    """

    def __init__(
        self,
        git_cap: IWorktreeGitProtocol,
        manifest_cap: IWorktreeManifestProtocol,
    ) -> None:
        self._git = git_cap
        self._manifest = manifest_cap

    # ─── Block 2: Module Contract ──────────────────────────────────────

    def execute(self, request: WorktreeRequest) -> WorktreeResult:
        if request.action == _CREATE_ACTION:
            return self._create(request)
        if request.action == _RM_ACTION:
            return self._rm(request)
        if request.action == _LS_ACTION:
            return self._manifest.manifest(request)
        if request.action == _ENSURE_ACTION:
            return self._ensure(request)
        if request.action == _GIT_CWD_ACTION:
            return self._git.git(request)
        raise WorktreeUsageError(
            f"worktree: unknown action {request.action!r}; expected one of "
            f"create, rm, ls, ensure, git-cwd"
        )

    # ─── Block 3: Module Helpers ───────────────────────────────────────

    def _resolve_repo(self, request: WorktreeRequest) -> str:
        """Return the request repo, or derive it from the current git tree.

        The slug is the remote ``origin`` repository name (the GitHub repo
        name) when available, falling back to the git toplevel directory
        name. This matches the host layer's ``repo_slug`` so worktrees land
        under ``~/develop/worktrees/<repo-name>/`` rather than the local
        folder name.
        """
        if request.repo:
            return request.repo
        return repo_slug()

    def _worktree_path(self, repo: str, name: str) -> str:
        """Return the target path ``~/develop/worktrees/<repo>/<name>`` for a worktree."""
        return str(worktree_root() / WORKTREE_MANIFEST_SUBDIR / repo / name)

    def _create(self, request: WorktreeRequest) -> WorktreeResult:
        repo = self._resolve_repo(request)
        path = self._worktree_path(repo, request.name)
        branch = request.branch or request.name
        parent = repo
        self._git.git(
            WorktreeRequest(
                action="add",
                path=path,
                branch=request.branch,
                base_branch=request.base_branch,
                force=request.force,
            )
        )
        data = self._manifest.manifest(
            WorktreeRequest(
                action="write",
                repo=repo,
                name=request.name,
                path=path,
                branch=branch,
                base_branch=request.base_branch,
                parent=parent,
            )
        )
        return WorktreeResult(payload=data.payload, exit_code=0)

    def _rm(self, request: WorktreeRequest) -> WorktreeResult:
        repo = self._resolve_repo(request)
        name = request.worktree_id or request.name
        data = self._manifest.manifest(
            WorktreeRequest(action="read", repo=repo, name=name)
        ).payload
        path = str(data["path"])
        self._git.git(WorktreeRequest(action="remove", path=path, force=request.force))
        removed = self._manifest.manifest(
            WorktreeRequest(action="remove", repo=repo, name=name)
        )
        return WorktreeResult(payload=removed.payload, exit_code=0)

    def _ensure(self, request: WorktreeRequest) -> WorktreeResult:
        repo = self._resolve_repo(request)
        name = request.name
        target = manifest_path(repo, name)
        if target.exists():
            data = self._manifest.manifest(
                WorktreeRequest(action="read", repo=repo, name=name)
            )
            return WorktreeResult(payload=data.payload, exit_code=0)
        path = self._worktree_path(repo, name)
        self._git.git(
            WorktreeRequest(action="add", path=path, base_branch=request.base_branch)
        )
        data = self._manifest.manifest(
            WorktreeRequest(
                action="write",
                repo=repo,
                name=name,
                path=path,
                branch=name,
                base_branch=request.base_branch,
                parent=repo,
            )
        )
        return WorktreeResult(payload=data.payload, exit_code=0)

    @classmethod
    def create(
        cls,
        git_cap: IWorktreeGitProtocol,
        manifest_cap: IWorktreeManifestProtocol,
    ) -> WorktreeAgent:
        return cls(git_cap=git_cap, manifest_cap=manifest_cap)

    def __repr__(self) -> str:
        return "WorktreeAgent()"
