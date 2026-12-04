"""Worktree coordination capability (AES capabilities layer).

Implements ICapabilitiesProtocol: coordinates the git and manifest
capability seams for the composite verbs (create, rm, ensure, ls).
Receives the two protocol seams via DI; performs no I/O directly.
"""

from __future__ import annotations

from shared.src.utility_sdc_common import repo_slug
from worktree.src.contract_worktree_protocol import (
    ICapabilitiesProtocol,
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

# ─── Block 1: Module Declaration ───────────────────────────────────────


class CapabilitiesWorktreeCoordinator(ICapabilitiesProtocol):
    """Git+manifest coordination capability for the worktree feature."""

    def __init__(
        self,
        git_cap: IWorktreeGitProtocol,
        manifest_cap: IWorktreeManifestProtocol,
    ) -> None:
        self._git = git_cap
        self._manifest = manifest_cap

    # ─── Block 2: Module Contract ──────────────────────────────────────

    def create(self, request: WorktreeRequest) -> WorktreeResult:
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

    def remove(self, request: WorktreeRequest) -> WorktreeResult:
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

    def ensure(self, request: WorktreeRequest) -> WorktreeResult:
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

    def ls(self, request: WorktreeRequest) -> WorktreeResult:
        return self._manifest.manifest(request)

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
        """Return the target path ``~/develop/worktrees/<repo>/<name>``."""
        return str(worktree_root() / WORKTREE_MANIFEST_SUBDIR / repo / name)

    def __repr__(self) -> str:
        return "CapabilitiesWorktreeCoordinator()"
