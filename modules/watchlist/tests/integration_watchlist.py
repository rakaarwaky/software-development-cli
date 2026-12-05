"""Integration tests for watchlist module and DI wiring.

Proves: module / crate / package + DI wiring.
"""

from __future__ import annotations

from unittest.mock import MagicMock

from cli.src.surface_sdc_command import reset_capabilities, set_capabilities
from watchlist.src.agent_watchlist_orchestrator import AgentWatchlist
from watchlist.src.capabilities_watchlist_add import CapabilitiesWatchlistAdd
from watchlist.src.capabilities_watchlist_list import CapabilitiesWatchlistList
from watchlist.src.capabilities_watchlist_remove import CapabilitiesWatchlistRemove
from watchlist.src.contract_watchlist_aggregate import IWatchlistAggregate


class TestWatchlistDIWiring:
    """Watchlist capabilities wired through root container and surface."""

    def test_root_container_wires_all_capabilities(self) -> None:
        from watchlist.src.root_watchlist_container import WatchlistContainer

        container = WatchlistContainer()
        assert isinstance(container.aggregate, IWatchlistAggregate)

    def test_set_capabilities_accepts_watchlist_aggregate(self) -> None:
        reset_capabilities()
        watchlist = AgentWatchlist(
            list_cap=CapabilitiesWatchlistList(),
            add_cap=CapabilitiesWatchlistAdd(),
            remove_cap=CapabilitiesWatchlistRemove(),
        )
        set_capabilities(
            host=MagicMock(),
            memory=MagicMock(),
            planner=MagicMock(),
            watchlist=watchlist,
        )

    def test_root_container_create_watchlist_feature_is_callable(self) -> None:
        from watchlist.src.root_watchlist_container import create_watchlist_feature

        feature = create_watchlist_feature()
        assert callable(getattr(feature, "dispatch", None))
