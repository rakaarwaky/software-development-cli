"""Worktree-domain capability contracts (AES contract layer, ABC).

Two capability seams for the native worktree feature:
  IWorktreeGitProtocol      — git worktree add/remove/list --porcelain
  IWorktreeManifestProtocol — JSON manifest read/write + status transitions
"""

from __future__ import annotations

from abc import ABC, abstractmethod

from shared.src.worktree.taxonomy_worktree_request import (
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


__all__ = [
    "IWorktreeGitProtocol",
    "IWorktreeManifestProtocol",
]

_layer_symbols = {
    "IWorktreeGitProtocol": IWorktreeGitProtocol,
    "IWorktreeManifestProtocol": IWorktreeManifestProtocol,
}