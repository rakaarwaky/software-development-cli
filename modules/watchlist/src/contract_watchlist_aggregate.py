"""Watchlist-domain aggregate contract (AES contract layer, ABC trait).

Single entry point for the watchlist agent orchestrator: dispatch a
watchlist request to the matching capability by its action string
(``list``, ``add``, or ``remove``). The surface calls ``dispatch`` with
a request and gets the matching typed result back.
"""

from __future__ import annotations

from abc import ABC, abstractmethod

from watchlist.src.taxonomy_watchlist_vo import (
    WatchlistRequest,
    WatchlistResult,
)


class IWatchlistAggregate(ABC):
    """Single entry point over the watchlist agent orchestrator."""

    @abstractmethod
    def dispatch(self, request: WatchlistRequest) -> WatchlistResult:
        """Route the watchlist request to the correct capability by action."""
        ...
