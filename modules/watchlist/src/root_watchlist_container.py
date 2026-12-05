"""Watchlist composition root — wires the watchlist capabilities into AgentWatchlist."""

from __future__ import annotations

from watchlist.src.contract_watchlist_aggregate import IWatchlistAggregate

from modules.watchlist.src.agent_watchlist_orchestrator import AgentWatchlist
from modules.watchlist.src.capabilities_watchlist_add import CapabilitiesWatchlistAdd
from modules.watchlist.src.capabilities_watchlist_list import CapabilitiesWatchlistList
from modules.watchlist.src.capabilities_watchlist_remove import (
    CapabilitiesWatchlistRemove,
)


class WatchlistContainer:
    """Construct the watchlist capabilities and orchestrator (wiring only)."""

    def __init__(self) -> None:
        self._orchestrator = AgentWatchlist(
            list_cap=CapabilitiesWatchlistList(),
            add_cap=CapabilitiesWatchlistAdd(),
            remove_cap=CapabilitiesWatchlistRemove(),
        )

    @property
    def aggregate(self) -> IWatchlistAggregate:
        return self._orchestrator


def create_watchlist_feature() -> IWatchlistAggregate:
    """Fully-wired watchlist feature aggregate (factory for entry / DI)."""
    return WatchlistContainer().aggregate
