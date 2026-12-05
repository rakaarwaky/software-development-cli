"""Watchlist agent orchestrator (AES agent layer).

Receives a watchlist request, routes it to the owning capability seam
by its action string (list, add, or remove), and returns the matching
typed result. Pure dispatch — no I/O, no computation.
"""

from __future__ import annotations

from shared.src.taxonomy_sdc_error import WatchlistUsageError
from watchlist.src.contract_watchlist_aggregate import IWatchlistAggregate
from watchlist.src.contract_watchlist_protocol import (
    IWatchlistAddProtocol,
    IWatchlistListProtocol,
    IWatchlistRemoveProtocol,
)
from watchlist.src.taxonomy_watchlist_vo import (
    WatchlistRequest,
    WatchlistResult,
)


class AgentWatchlist(IWatchlistAggregate):
    """Agent orchestrator for the watchlist feature.

    Routes each request to the list, add, or remove capability seam by
    the request's action string.
    """

    def __init__(
        self,
        list_cap: IWatchlistListProtocol,
        add_cap: IWatchlistAddProtocol,
        remove_cap: IWatchlistRemoveProtocol,
    ) -> None:
        self._list = list_cap
        self._add = add_cap
        self._remove = remove_cap

    # ─── Block 2: Module Contract ──────────────────────────────────────

    def dispatch(self, request: WatchlistRequest) -> WatchlistResult:
        if request.action == "list":
            return self._list.list_(request)
        if request.action == "add":
            return self._add.add(request)
        if request.action == "remove":
            return self._remove.remove(request)
        raise WatchlistUsageError(
            f"watchlist: unknown action {request.action!r}"
        )

    # ─── Block 3: Module Helpers ───────────────────────────────────────

    @classmethod
    def create(
        cls,
        list_cap: IWatchlistListProtocol,
        add_cap: IWatchlistAddProtocol,
        remove_cap: IWatchlistRemoveProtocol,
    ) -> AgentWatchlist:
        return cls(
            list_cap=list_cap,
            add_cap=add_cap,
            remove_cap=remove_cap,
        )

    def __repr__(self) -> str:
        return "AgentWatchlist()"
