"""Worktree coordination capability (AES capabilities layer).

Implements ICapabilitiesProtocol: coordinates the git and manifest
capability seams for the composite verbs (create, rm, ls).
Receives the two protocol seams via DI; performs no I/O directly.
"""

from __future__ import annotations

from shared.src.taxonomy_sdc_constant import WORKTREE_DIR_SUBDIR
from shared.src.taxonomy_sdc_error import WorktreeUsageError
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
        name = request.name
        target = manifest_path(repo, name)
        if target.exists():
            data = self._manifest.read(WorktreeRequest(repo=repo, name=name))
            return WorktreeResult(payload=data.payload, exit_code=0)
        path = self._worktree_path(repo, name)
        branch = request.branch or name
        self._git.add(WorktreeRequest(path=path, branch=branch))
        data = self._manifest.write(
            WorktreeRequest(
                name=name,
                repo=repo,
                path=path,
                branch=branch,
                parent=repo,
            )
        )
        return WorktreeResult(payload=data.payload, exit_code=0)

    def remove(self, request: WorktreeRequest) -> WorktreeResult:
        repo = self._resolve_repo(request)
        name = request.name
        target = manifest_path(repo, name)
        if not target.exists():
            raise WorktreeUsageError(
                f"worktree: manifest not found: {name} (repo: {repo})"
            )
        data = self._manifest.read(WorktreeRequest(repo=repo, name=name))
        path = str(data.payload["path"])
        removed = self._manifest.remove(WorktreeRequest(repo=repo, name=name))
        self._git.remove(WorktreeRequest(path=path, force=request.force))
        return WorktreeResult(payload=removed.payload, exit_code=0)

    def ls(self, request: WorktreeRequest) -> WorktreeResult:
        return self._manifest.ls(request)

    # ─── Block 3: Module Helpers ───────────────────────────────────────

    def _resolve_repo(self, request: WorktreeRequest) -> str:
        """Return the request repo, or derive it from the current git tree.

        The slug is the remote ``origin`` repository name (the GitHub repo
        name) when available, falling back to the git toplevel directory
        name. This matches the host layer's ``repo_slug`` so worktrees land
        under ``~/develop/<repo-name>/worktrees/`` rather than the local
        folder name.
        """
        if request.repo:
            return request.repo
        return repo_slug()

    def _worktree_path(self, repo: str, name: str) -> str:
        """Return the target path ``~/develop/<repo>/worktrees/<name>``."""
        return str(worktree_root() / repo / WORKTREE_DIR_SUBDIR / name)

    def __repr__(self) -> str:
        return "CapabilitiesWorktreeCoordinator()"
