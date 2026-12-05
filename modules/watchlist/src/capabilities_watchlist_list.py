"""Watchlist list capability (AES capabilities layer).

Implements IWatchlistListProtocol: list entries in the per-user repo
watchlist ``~/develop/repo.json``. The file is loaded with a
trailing-comma-tolerant parser.
"""

from __future__ import annotations

from shared.src.taxonomy_sdc_error import WatchlistError, WatchlistUsageError
from watchlist.src.contract_watchlist_protocol import IWatchlistListProtocol
from watchlist.src.taxonomy_watchlist_constant import VALID_WATCHLIST_ACTIONS
from watchlist.src.taxonomy_watchlist_vo import (
    WatchlistRequest,
    WatchlistResult,
)
from watchlist.src.utility_watchlist_helper import (
    load_watchlist,
    watchlist_path,
)

# ─── Block 1: Module Declaration ──────────────────────────────────────


class CapabilitiesWatchlistList(IWatchlistListProtocol):
    """List entries from the repo watchlist capability."""

    # ─── Block 2: Module Contract ──────────────────────────────────────

    def list_(self, request: WatchlistRequest) -> WatchlistResult:
        if request.action not in VALID_WATCHLIST_ACTIONS:
            raise WatchlistUsageError(
                f"watchlist: unknown action {request.action!r}; "
                f"expected one of {VALID_WATCHLIST_ACTIONS!r}"
            )
        path = watchlist_path()
        if not path.exists():
            raise WatchlistError(f"watchlist: no repo.json at {path}")
        data = load_watchlist(path)
        repos = data.get("repos", [])
        if request.repo:
            repos = [r for r in repos if r.get("name") == request.repo]
        return WatchlistResult(action="list", entries=repos)

    # ─── Block 3: Module Helpers ───────────────────────────────────────

    def __repr__(self) -> str:
        return "CapabilitiesWatchlistList()"
