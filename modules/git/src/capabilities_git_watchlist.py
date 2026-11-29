"""Watchlist capability (AES capabilities layer).

Implements IGitWatchlistProtocol: list/get/add/remove entries in the
per-user repo watchlist ``~/develop/repo.json``. The file is loaded with
a trailing-comma-tolerant parser and saved atomically.
"""

from __future__ import annotations

from shared.src.common.taxonomy_sdc_error import GitError, GitUsageError
from shared.src.git.contract_git_protocol import IGitWatchlistProtocol
from shared.src.git.taxonomy_git_constant import VALID_WATCHLIST_ACTIONS
from shared.src.git.taxonomy_git_request import GitWatchlistRequest, GitWatchlistResult
from shared.src.git.utility_git_helper import (
    load_watchlist,
    save_watchlist,
    watchlist_path,
)

# ─── Block 1: Module Declaration ──────────────────────────────────────


class CapabilitiesGitWatchlist(IGitWatchlistProtocol):
    """Read/write the repo watchlist capability."""

    # ─── Block 2: Module Contract ──────────────────────────────────────

    def watchlist(self, request: GitWatchlistRequest) -> GitWatchlistResult:
        if request.action not in VALID_WATCHLIST_ACTIONS:
            raise GitUsageError(
                f"git: unknown watchlist action {request.action!r}; "
                f"expected one of {VALID_WATCHLIST_ACTIONS!r}"
            )
        path = watchlist_path()
        if not path.exists():
            raise GitError(f"git: no repo.json at {path}")
        data = load_watchlist(path)

        if request.action == "list":
            return self._list(data)
        if request.action == "get":
            return self._get(data, request)
        if request.action == "add":
            return self._add(path, data, request)
        return self._remove(path, data, request)

    # ─── Block 3: Module Helpers ───────────────────────────────────────

    @staticmethod
    def _entry(data: dict, owner: str, name: str) -> dict | None:
        return next(
            (
                r
                for r in data.get("repos", [])
                if r.get("owner") == owner and r.get("name") == name
            ),
            None,
        )

    def _list(self, data: dict) -> GitWatchlistResult:
        return GitWatchlistResult(action="list", entries=data.get("repos", []))

    def _get(self, data: dict, request: GitWatchlistRequest) -> GitWatchlistResult:
        entry = self._entry(data, request.owner, request.name)
        return GitWatchlistResult(action="get", entry=entry or {})

    def _add(
        self, path, data: dict, request: GitWatchlistRequest
    ) -> GitWatchlistResult:
        entry = self._entry(data, request.owner, request.name)
        if entry:
            return GitWatchlistResult(action="add", entry=entry)
        new_entry = {
            "owner": request.owner,
            "name": request.name,
            "path": request.path,
            "base_branch": request.base_branch,
        }
        data.setdefault("repos", []).append(new_entry)
        save_watchlist(path, data)
        return GitWatchlistResult(action="add", entry=new_entry)

    def _remove(
        self, path, data: dict, request: GitWatchlistRequest
    ) -> GitWatchlistResult:
        before = len(data.get("repos", []))
        data["repos"] = [
            r
            for r in data.get("repos", [])
            if not (r.get("owner") == request.owner and r.get("name") == request.name)
        ]
        if len(data["repos"]) == before:
            raise GitError(
                f"git: no entry for {request.owner}/{request.name}"
            )
        save_watchlist(path, data)
        return GitWatchlistResult(action="remove", removed=True)

    def __repr__(self) -> str:
        return "CapabilitiesGitWatchlist()"