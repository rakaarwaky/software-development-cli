"""Git-domain capability contracts (AES contract layer, ABC).

Three rich capability seams for the repo/GitHub-awareness feature:
  IGitWatchlistProtocol — read/write ``~/develop/repo.json``
  IGitGhChecksProtocol  — gh pr checks → green/red/pending verdict
  IGitGhGateProtocol    — gh pr view merge (author) verdict
"""

from __future__ import annotations

from abc import ABC, abstractmethod

from shared.src.git.taxonomy_git_request import (
    GitChecksRequest,
    GitChecksResult,
    GitGateRequest,
    GitGateResult,
    GitWatchlistRequest,
    GitWatchlistResult,
)


class IGitWatchlistProtocol(ABC):
    """Read/write the repo watchlist capability seam."""

    @abstractmethod
    def watchlist(self, request: GitWatchlistRequest) -> GitWatchlistResult:
        """List, get, add, or remove a ``repo.json`` entry."""
        ...


class IGitGhChecksProtocol(ABC):
    """GitHub PR checks capability seam."""

    @abstractmethod
    def checks(self, request: GitChecksRequest) -> GitChecksResult:
        """Return the green/red/pending verdict for a PR's checks."""
        ...


class IGitGhGateProtocol(ABC):
    """Author gate capability seam."""

    @abstractmethod
    def gate(self, request: GitGateRequest) -> GitGateResult:
        """Return the author/merge verdict for a PR."""
        ...


__all__ = [
    "IGitGhChecksProtocol",
    "IGitGhGateProtocol",
    "IGitWatchlistProtocol",
]

_layer_symbols = {
    "IGitGhChecksProtocol": IGitGhChecksProtocol,
    "IGitGhGateProtocol": IGitGhGateProtocol,
    "IGitWatchlistProtocol": IGitWatchlistProtocol,
}