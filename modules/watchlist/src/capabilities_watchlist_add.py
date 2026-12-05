"""Watchlist add capability (AES capabilities layer).

Implements IWatchlistAddProtocol: add an entry to the per-user repo
watchlist ``~/develop/repo.json``. An existing entry is returned
unchanged; a new entry is appended and saved atomically.
"""

from __future__ import annotations

from shared.src.taxonomy_sdc_error import WatchlistError, WatchlistUsageError
from watchlist.src.contract_watchlist_protocol import IWatchlistAddProtocol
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


class CapabilitiesWatchlistAdd(IWatchlistAddProtocol):
    """Add an entry to the repo watchlist capability."""

    # ─── Block 2: Module Contract ──────────────────────────────────────

    def add(self, request: WatchlistRequest) -> WatchlistResult:
        if request.action not in VALID_WATCHLIST_ACTIONS:
            raise WatchlistUsageError(
                f"watchlist: unknown action {request.action!r}; "
                f"expected one of {VALID_WATCHLIST_ACTIONS!r}"
            )
        path = watchlist_path()
        if not path.exists():
            raise WatchlistError(f"watchlist: no repo.json at {path}")
        data = load_watchlist(path)

        entry = self._find_by_name(data, request.name)
        if entry:
            return WatchlistResult(action="add", entry=entry)
        new_entry: dict = {"name": request.name, "path": request.path}
        if request.url:
            new_entry["url"] = request.url
        if request.branch:
            new_entry["branch"] = request.branch
        if request.ci_yaml:
            new_entry["ci.yaml"] = request.ci_yaml
        if request.mergify_yaml:
            new_entry["mergify.yaml"] = request.mergify_yaml
        if request.release_yaml:
            new_entry["release.yaml"] = request.release_yaml
        data.setdefault("repos", []).append(new_entry)
        save_watchlist(path, data)
        return WatchlistResult(action="add", entry=new_entry)

    # ─── Block 3: Module Helpers ───────────────────────────────────────

    @staticmethod
    def _find_by_name(data: dict, name: str) -> dict | None:
        return next(
            (
                r
                for r in data.get("repos", [])
                if r.get("name") == name
            ),
            None,
        )

    def __repr__(self) -> str:
        return "CapabilitiesWatchlistAdd()"
