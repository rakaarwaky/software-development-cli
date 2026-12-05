"""E2E tests for the watchlist feature.

Proves: full request lifecycle.
"""

from __future__ import annotations

from watchlist.src.agent_watchlist_orchestrator import AgentWatchlist
from watchlist.src.capabilities_watchlist_add import CapabilitiesWatchlistAdd
from watchlist.src.capabilities_watchlist_list import CapabilitiesWatchlistList
from watchlist.src.capabilities_watchlist_remove import CapabilitiesWatchlistRemove
from watchlist.src.taxonomy_watchlist_vo import WatchlistRequest


def _make_orchestrator() -> AgentWatchlist:
    return AgentWatchlist(
        list_cap=CapabilitiesWatchlistList(),
        add_cap=CapabilitiesWatchlistAdd(),
        remove_cap=CapabilitiesWatchlistRemove(),
    )


class TestWatchlistE2E:
    """Full lifecycle: watchlist list/add/remove."""

    def test_watchlist_list_returns_entries(self, repo_json, isolated_home) -> None:
        agent = _make_orchestrator()
        result = agent.dispatch(WatchlistRequest(action="list"))
        assert result.action == "list"
        assert len(result.entries) == 2

    def test_watchlist_add_new_entry(self, repo_json, isolated_home) -> None:
        agent = _make_orchestrator()
        result = agent.dispatch(
            WatchlistRequest(
                action="add",
                name="new-repo",
                path="/tmp/new-repo",
                url="https://github.com/rakaarwaky/new-repo.git",
                branch="main",
            )
        )
        assert result.action == "add"
        assert result.entry["name"] == "new-repo"

    def test_watchlist_remove_entry(self, repo_json, isolated_home) -> None:
        agent = _make_orchestrator()
        result = agent.dispatch(
            WatchlistRequest(action="remove", name="my-repo")
        )
        assert result.action == "remove"
        assert result.removed is True
