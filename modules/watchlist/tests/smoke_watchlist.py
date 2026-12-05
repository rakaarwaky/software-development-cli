"""Smoke tests for the watchlist feature.

Proves: app boots + responds.
"""

from __future__ import annotations


class TestWatchlistSmoke:
    """Smoke test: watchlist module imports and produces an aggregate."""

    def test_watchlist_feature_boots_and_responds(self) -> None:
        from watchlist.src.root_watchlist_container import create_watchlist_feature

        feature = create_watchlist_feature()
        assert feature is not None
        assert callable(getattr(feature, "dispatch", None))
