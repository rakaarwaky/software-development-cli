"""Watchlist remove capability (AES capabilities layer).

Implements IWatchlistRemoveProtocol: remove an entry from the per-user
repo watchlist ``~/develop/repo.json``. A missing entry is a no-op
(``removed=False``, exit 0), matching the host cleanup convention.
"""

from __future__ import annotations

from shared.src.taxonomy_sdc_error import WatchlistError, WatchlistUsageError
from watchlist.src.contract_watchlist_protocol import IWatchlistRemoveProtocol
from watchlist.src.taxonomy_watchlist_constant import VALID_WATCHLIST_ACTIONS
from watchlist.src.taxonomy_watchlist_vo import (
    WatchlistRequest,
    WatchlistResult,
)
from watchlist.src.utility_watchlist_helper import (
    load_watchlist,
    save_watchlist,
    watchlist_path,
)

# ─── Block 1: Module Declaration ──────────────────────────────────────


class CapabilitiesWatchlistRemove(IWatchlistRemoveProtocol):
    """Remove an entry from the repo watchlist capability."""

    # ─── Block 2: Module Contract ──────────────────────────────────────

    def remove(self, request: WatchlistRequest) -> WatchlistResult:
        if request.action not in VALID_WATCHLIST_ACTIONS:
            raise WatchlistUsageError(
                f"watchlist: unknown action {request.action!r}; "
                f"expected one of {VALID_WATCHLIST_ACTIONS!r}"
            )
        path = watchlist_path()
        if not path.exists():
            raise WatchlistError(f"watchlist: no repo.json at {path}")
        data = load_watchlist(path)

        before = len(data.get("repos", []))
        data["repos"] = [
            r
            for r in data.get("repos", [])
            if r.get("name") != request.name
        ]
        if len(data["repos"]) == before:
            return WatchlistResult(action="remove", removed=False)
        save_watchlist(path, data)
        return WatchlistResult(action="remove", removed=True)

    # ─── Block 3: Module Helpers ───────────────────────────────────────

    def __repr__(self) -> str:
        return "CapabilitiesWatchlistRemove()"
