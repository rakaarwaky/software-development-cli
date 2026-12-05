"""Watchlist-domain capability contracts (AES contract layer, ABC).

Three capability seams for the repo watchlist feature:
  IWatchlistListProtocol  — list entries from ``~/develop/repo.json``
  IWatchlistAddProtocol   — add an entry to ``~/develop/repo.json``
  IWatchlistRemoveProtocol— remove an entry from ``~/develop/repo.json``
"""

from __future__ import annotations

from abc import ABC, abstractmethod

from watchlist.src.taxonomy_watchlist_vo import (
    WatchlistRequest,
    WatchlistResult,
)


class IWatchlistListProtocol(ABC):
    """List entries from the repo watchlist capability seam."""

    @abstractmethod
    def list_(self, request: WatchlistRequest) -> WatchlistResult:
        """Return the full ``repos`` array from ``repo.json``."""
        ...


class IWatchlistAddProtocol(ABC):
    """Add an entry to the repo watchlist capability seam."""

    @abstractmethod
    def add(self, request: WatchlistRequest) -> WatchlistResult:
        """Append a new entry or return the existing one unchanged."""
        ...


class IWatchlistRemoveProtocol(ABC):
    """Remove an entry from the repo watchlist capability seam."""

    @abstractmethod
    def remove(self, request: WatchlistRequest) -> WatchlistResult:
        """Drop the entry matching ``request.name``; raise on missing."""
        ...


__all__ = [
    "IWatchlistAddProtocol",
    "IWatchlistListProtocol",
    "IWatchlistRemoveProtocol",
]

_layer_symbols = {
    "IWatchlistAddProtocol": IWatchlistAddProtocol,
    "IWatchlistListProtocol": IWatchlistListProtocol,
    "IWatchlistRemoveProtocol": IWatchlistRemoveProtocol,
}
