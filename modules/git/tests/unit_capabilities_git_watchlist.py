"""Unit tests for CapabilitiesGitWatchlist.

Covers FRD FR-GIT-001 test cases:
- list returns the full repos array
- get returns one entry by owner+name, or {} when absent
- add appends a missing entry; existing entry returned unchanged
- remove drops the entry; missing entry raises GitError
- trailing-comma repo.json loads via the fallback parser
- unknown action raises GitUsageError (exit code 2)
- missing repo.json raises GitError (exit code 1)
"""

from __future__ import annotations

import json

import pytest

from shared.src.common.taxonomy_sdc_error import GitError, GitUsageError
from shared.src.git.taxonomy_git_request import GitWatchlistRequest

from git.src.capabilities_git_watchlist import CapabilitiesGitWatchlist


@pytest.fixture()
def cap():
    return CapabilitiesGitWatchlist()


# ─── list ────────────────────────────────────────────────────────────


class TestWatchlistList:
    def test_list_returns_all_entries(self, cap, repo_json):
        result = cap.watchlist(GitWatchlistRequest(action="list"))
        assert result.action == "list"
        assert len(result.entries) == 2
        names = {e["name"] for e in result.entries}
        assert names == {"my-repo", "other-repo"}


# ─── get ─────────────────────────────────────────────────────────────


class TestWatchlistGet:
    def test_get_existing_entry(self, cap, repo_json):
        result = cap.watchlist(
            GitWatchlistRequest(action="get", owner="rakaarwaky", name="my-repo")
        )
        assert result.entry["name"] == "my-repo"
        assert result.entry["base_branch"] == "main"

    def test_get_missing_entry_returns_empty(self, cap, repo_json):
        result = cap.watchlist(
            GitWatchlistRequest(action="get", owner="rakaarwaky", name="nope")
        )
        assert result.entry == {}


# ─── add ─────────────────────────────────────────────────────────────


class TestWatchlistAdd:
    def test_add_appends_missing_entry(self, cap, repo_json):
        result = cap.watchlist(
            GitWatchlistRequest(
                action="add",
                owner="rakaarwaky",
                name="new-repo",
                path="/tmp/new-repo",
                base_branch="main",
            )
        )
        assert result.entry["name"] == "new-repo"
        data = json.loads(repo_json.read_text())
        assert len(data["repos"]) == 3

    def test_add_existing_entry_unchanged(self, cap, repo_json):
        result = cap.watchlist(
            GitWatchlistRequest(
                action="add",
                owner="rakaarwaky",
                name="my-repo",
                path="/tmp/ignored",
                base_branch="ignored",
            )
        )
        assert result.entry["base_branch"] == "main"
        data = json.loads(repo_json.read_text())
        assert len(data["repos"]) == 2


# ─── remove ──────────────────────────────────────────────────────────


class TestWatchlistRemove:
    def test_remove_drops_entry(self, cap, repo_json):
        result = cap.watchlist(
            GitWatchlistRequest(action="remove", owner="rakaarwaky", name="my-repo")
        )
        assert result.removed is True
        data = json.loads(repo_json.read_text())
        assert len(data["repos"]) == 1

    def test_remove_missing_raises_git_error(self, cap, repo_json):
        with pytest.raises(GitError, match="no entry"):
            cap.watchlist(
                GitWatchlistRequest(action="remove", owner="rakaarwaky", name="nope")
            )


# ─── trailing-comma loader ───────────────────────────────────────────


class TestTrailingCommaLoader:
    def test_loads_trailing_comma_repo_json(self, cap, repo_json_trailing_comma):
        result = cap.watchlist(GitWatchlistRequest(action="list"))
        assert len(result.entries) == 1
        assert result.entries[0]["name"] == "my-repo"


# ─── error paths ─────────────────────────────────────────────────────


class TestWatchlistErrors:
    def test_unknown_action_raises_usage_error(self, cap, repo_json):
        with pytest.raises(GitUsageError) as exc:
            cap.watchlist(GitWatchlistRequest(action="bogus"))
        assert exc.value.exit_code == 2
        assert "unknown watchlist action" in str(exc.value)

    def test_missing_repo_json_raises_git_error(self, cap, develop_root):
        with pytest.raises(GitError, match="no repo.json"):
            cap.watchlist(GitWatchlistRequest(action="list"))