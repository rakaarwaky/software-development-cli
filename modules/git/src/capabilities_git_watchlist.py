"""Watchlist capability (AES capabilities layer).

Implements IGitWatchlistProtocol: list/add/remove entries in the
per-user repo watchlist ``~/develop/repo.json``. The file is loaded with
a trailing-comma-tolerant parser and saved atomically.
"""

from __future__ import annotations

from git.src.contract_git_protocol import IGitWatchlistProtocol
from git.src.taxonomy_git_constant import VALID_WATCHLIST_ACTIONS
from git.src.taxonomy_git_request import GitWatchlistRequest, GitWatchlistResult
from git.src.utility_git_helper import (
    load_watchlist,
    save_watchlist,
    watchlist_path,
)
from shared.src.taxonomy_sdc_error import GitError, GitUsageError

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
        if request.action == "add":
            return self._add(path, data, request)
        return self._remove(path, data, request)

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

    def _list(self, data: dict) -> GitWatchlistResult:
        return GitWatchlistResult(action="list", entries=data.get("repos", []))

    def _add(
        self, path, data: dict, request: GitWatchlistRequest
    ) -> GitWatchlistResult:
        entry = self._find_by_name(data, request.name)
        if entry:
            return GitWatchlistResult(action="add", entry=entry)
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
        return GitWatchlistResult(action="add", entry=new_entry)

    def _remove(
        self, path, data: dict, request: GitWatchlistRequest
    ) -> GitWatchlistResult:
        before = len(data.get("repos", []))
        data["repos"] = [
            r
            for r in data.get("repos", [])
            if r.get("name") != request.name
        ]
        if len(data["repos"]) == before:
            raise GitError(f"git: no entry for {request.name!r}")
        save_watchlist(path, data)
        return GitWatchlistResult(action="remove", removed=True)

    def __repr__(self) -> str:
        return "CapabilitiesGitWatchlist()"
