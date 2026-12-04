"""Worktree-domain capability contracts (AES contract layer, ABC).

Two capability seams for the native worktree feature:
  IWorktreeGitProtocol      — git worktree add/remove/list --porcelain
  IWorktreeManifestProtocol — JSON manifest read/write + status transitions

One composite seam:
  ICapabilitiesProtocol    — the git+manifest coordination operations the
                             orchestrator performs (create, rm, ensure, ls).
"""

from __future__ import annotations

from abc import ABC, abstractmethod

from worktree.src.taxonomy_worktree_request import (
    WorktreeRequest,
    WorktreeResult,
)


class IWorktreeGitProtocol(ABC):
    """Git worktree subprocess capability seam."""

    @abstractmethod
    def git(self, request: WorktreeRequest) -> WorktreeResult:
        """Run a git worktree add/remove/list --porcelain operation."""
        ...


class IWorktreeManifestProtocol(ABC):
    """Worktree manifest capability seam."""

    @abstractmethod
    def manifest(self, request: WorktreeRequest) -> WorktreeResult:
        """Read, write, or transition a worktree manifest entry."""
        ...


class ICapabilitiesProtocol(ABC):
    """Git+manifest coordination capability seam.

    Implements the composite verbs the orchestrator dispatches: create, rm,
    ensure, ls. Each verb coordinates one or more of the underlying git and
    manifest capability seams.
    """

    @abstractmethod
    def create(self, request: WorktreeRequest) -> WorktreeResult:
        """Create a git worktree and persist its manifest entry."""
        ...

    @abstractmethod
    def remove(self, request: WorktreeRequest) -> WorktreeResult:
        """Remove a git worktree and its manifest entry."""
        ...

    @abstractmethod
    def ensure(self, request: WorktreeRequest) -> WorktreeResult:
        """Ensure a worktree exists; create it if missing."""
        ...

    @abstractmethod
    def ls(self, request: WorktreeRequest) -> WorktreeResult:
        """List worktree manifest entries."""
        ...


__all__ = [
    "ICapabilitiesProtocol",
    "IWorktreeGitProtocol",
    "IWorktreeManifestProtocol",
]

_layer_symbols = {
    "ICapabilitiesProtocol": ICapabilitiesProtocol,
    "IWorktreeGitProtocol": IWorktreeGitProtocol,
    "IWorktreeManifestProtocol": IWorktreeManifestProtocol,
}
