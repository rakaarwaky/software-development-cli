"""Contract tests for watchlist protocols.

Verifies that watchlist capabilities implement their protocol interfaces:
- IWatchlistListProtocol
- IWatchlistAddProtocol
- IWatchlistRemoveProtocol
- IWatchlistAggregate
"""

from __future__ import annotations

from watchlist.src.contract_watchlist_aggregate import IWatchlistAggregate
from watchlist.src.contract_watchlist_protocol import (
    IWatchlistAddProtocol,
    IWatchlistListProtocol,
    IWatchlistRemoveProtocol,
)


class TestIWatchlistListProtocol:
    """IWatchlistListProtocol contract: list_ method exists."""

    def test_capabilities_watchlist_list_implements_protocol(self) -> None:
        from watchlist.src.capabilities_watchlist_list import CapabilitiesWatchlistList

        cap = CapabilitiesWatchlistList()
        assert isinstance(cap, IWatchlistListProtocol)

    def test_capabilities_watchlist_list_has_list_method(self) -> None:
        from watchlist.src.capabilities_watchlist_list import CapabilitiesWatchlistList

        cap = CapabilitiesWatchlistList()
        assert hasattr(cap, "list_")
        assert callable(cap.list_)


class TestIWatchlistAddProtocol:
    """IWatchlistAddProtocol contract: add method exists."""

    def test_capabilities_watchlist_add_implements_protocol(self) -> None:
        from watchlist.src.capabilities_watchlist_add import CapabilitiesWatchlistAdd

        cap = CapabilitiesWatchlistAdd()
        assert isinstance(cap, IWatchlistAddProtocol)

    def test_capabilities_watchlist_add_has_add_method(self) -> None:
        from watchlist.src.capabilities_watchlist_add import CapabilitiesWatchlistAdd

        cap = CapabilitiesWatchlistAdd()
        assert hasattr(cap, "add")
        assert callable(cap.add)


class TestIWatchlistRemoveProtocol:
    """IWatchlistRemoveProtocol contract: remove method exists."""

    def test_capabilities_watchlist_remove_implements_protocol(self) -> None:
        from watchlist.src.capabilities_watchlist_remove import CapabilitiesWatchlistRemove

        cap = CapabilitiesWatchlistRemove()
        assert isinstance(cap, IWatchlistRemoveProtocol)

    def test_capabilities_watchlist_remove_has_remove_method(self) -> None:
        from watchlist.src.capabilities_watchlist_remove import CapabilitiesWatchlistRemove

        cap = CapabilitiesWatchlistRemove()
        assert hasattr(cap, "remove")
        assert callable(cap.remove)


class TestIWatchlistAggregate:
    """IWatchlistAggregate contract: dispatch method exists."""

    def test_agent_watchlist_implements_aggregate(self) -> None:
        from watchlist.src.agent_watchlist_orchestrator import AgentWatchlist
        from watchlist.src.capabilities_watchlist_add import CapabilitiesWatchlistAdd
        from watchlist.src.capabilities_watchlist_list import CapabilitiesWatchlistList
        from watchlist.src.capabilities_watchlist_remove import CapabilitiesWatchlistRemove

        agent = AgentWatchlist(
            list_cap=CapabilitiesWatchlistList(),
            add_cap=CapabilitiesWatchlistAdd(),
            remove_cap=CapabilitiesWatchlistRemove(),
        )
        assert isinstance(agent, IWatchlistAggregate)

    def test_agent_watchlist_has_dispatch_method(self) -> None:
        from watchlist.src.agent_watchlist_orchestrator import AgentWatchlist
        from watchlist.src.capabilities_watchlist_add import CapabilitiesWatchlistAdd
        from watchlist.src.capabilities_watchlist_list import CapabilitiesWatchlistList
        from watchlist.src.capabilities_watchlist_remove import CapabilitiesWatchlistRemove

        agent = AgentWatchlist(
            list_cap=CapabilitiesWatchlistList(),
            add_cap=CapabilitiesWatchlistAdd(),
            remove_cap=CapabilitiesWatchlistRemove(),
        )
        assert hasattr(agent, "dispatch")
        assert callable(agent.dispatch)


class TestRootContainerContract:
    """Root container exposes IWatchlistAggregate."""

    def test_create_watchlist_feature_returns_aggregate(self) -> None:
        from watchlist.src.root_watchlist_container import create_watchlist_feature

        feature = create_watchlist_feature()
        assert isinstance(feature, IWatchlistAggregate)
