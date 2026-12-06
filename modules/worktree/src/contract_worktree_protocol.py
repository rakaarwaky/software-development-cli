"""Worktree-domain capability contracts (AES contract layer, ABC).

Two capability seams for the native worktree feature:
  IWorktreeGitProtocol      — git worktree add/remove/list --porcelain
  IWorktreeManifestProtocol — JSON manifest read/write + status transitions

One composite seam:
  ICapabilitiesProtocol    — the git+manifest coordination operations the
                             orchestrator performs (create, rm, ls).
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
    def add(self, request: WorktreeRequest) -> WorktreeResult:
        """Create a git worktree at ``request.path``."""
        ...

    @abstractmethod
    def remove(self, request: WorktreeRequest) -> WorktreeResult:
        """Remove a git worktree at ``request.path``."""
        ...

    @abstractmethod
    def list_worktrees(self) -> WorktreeResult:
        """List git worktrees via ``git worktree list --porcelain``."""
        ...


class IWorktreeManifestProtocol(ABC):
    """Worktree manifest capability seam."""

    @abstractmethod
    def ls(self, request: WorktreeRequest) -> WorktreeResult:
        """List worktree manifest entries, optionally filtered by ``request.repo``."""
        ...

    @abstractmethod
    def write(self, request: WorktreeRequest) -> WorktreeResult:
        """Persist a worktree manifest entry."""
        ...

    @abstractmethod
    def read(self, request: WorktreeRequest) -> WorktreeResult:
        """Read a worktree manifest entry."""
        ...

    @abstractmethod
    def remove(self, request: WorktreeRequest) -> WorktreeResult:
        """Delete a worktree manifest entry and return its last payload."""
        ...

    @abstractmethod
    def set_status(self, request: WorktreeRequest) -> WorktreeResult:
        """Transition a worktree manifest status."""
        ...


class ICapabilitiesProtocol(ABC):
    """Git+manifest coordination capability seam.

    Implements the composite verbs the orchestrator dispatches: create, rm,
    ls. Each verb coordinates one or more of the underlying git and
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
