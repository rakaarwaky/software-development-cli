"""Git-domain aggregate contract (AES contract layer, ABC trait).

Single entry point for the git agent orchestrator: dispatch a git
request to the right capability by its concrete request type
(watchlist, checks, or gate). The surface calls ``dispatch`` with a
request and gets the matching typed result back.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Union

from shared.src.git.taxonomy_git_request import (
    GitChecksRequest,
    GitChecksResult,
    GitGateRequest,
    GitGateResult,
    GitWatchlistRequest,
    GitWatchlistResult,
)

GitRequest = Union[GitWatchlistRequest, GitChecksRequest, GitGateRequest]
"""Any git request dispatched through the aggregate."""

GitResult = Union[GitWatchlistResult, GitChecksResult, GitGateResult]
"""Any git result returned by the aggregate."""


class IGitAggregate(ABC):
    """Single entry point over the git agent orchestrator."""

    @abstractmethod
    def dispatch(self, request: GitRequest) -> GitResult:
        """Route the git request to the correct capability by request type."""
        ...