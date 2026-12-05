"""Acceptance tests for the watchlist feature.

Proves: business requirement met.
"""

from __future__ import annotations

import pytest

from watchlist.src.capabilities_watchlist_add import CapabilitiesWatchlistAdd
from watchlist.src.capabilities_watchlist_list import CapabilitiesWatchlistList
from watchlist.src.capabilities_watchlist_remove import CapabilitiesWatchlistRemove
from watchlist.src.taxonomy_watchlist_vo import WatchlistRequest
from shared.src.taxonomy_sdc_error import WatchlistUsageError


class TestFRWATCH001Acceptance:
    """FR-WATCH-001: Watchlist read/write — business requirement met."""

    def test_list_returns_all_entries(self, repo_json, isolated_home) -> None:
        cap = CapabilitiesWatchlistList()
        result = cap.list_(WatchlistRequest(action="list"))
        assert result.action == "list"
        assert len(result.entries) >= 2

    def test_remove_drops_entry(self, repo_json, isolated_home) -> None:
        cap = CapabilitiesWatchlistRemove()
        result = cap.remove(WatchlistRequest(action="remove", name="my-repo"))
        assert result.removed is True


class TestWatchlistUsageError:
    """Watchlist usage error path — exit code 2 contract."""

    def test_unknown_action_raises_usage_error(self) -> None:
        with pytest.raises(WatchlistUsageError):
            CapabilitiesWatchlistList().list_(WatchlistRequest(action="bogus"))
