"""Unit tests for CapabilitiesWatchlistList, CapabilitiesWatchlistAdd, CapabilitiesWatchlistRemove.

Covers FRD FR-WATCH-001 test cases:
- list returns the full repos array
- add appends a missing entry; existing entry returned unchanged
- remove drops the entry; missing entry is a no-op (removed=False, exit 0)
- trailing-comma repo.json loads via the fallback parser
- unknown action raises WatchlistUsageError (exit code 2)
- missing repo.json raises WatchlistError (exit code 1)
"""

from __future__ import annotations

import json

import pytest
from watchlist.src.capabilities_watchlist_list import CapabilitiesWatchlistList
from watchlist.src.capabilities_watchlist_add import CapabilitiesWatchlistAdd
from watchlist.src.capabilities_watchlist_remove import CapabilitiesWatchlistRemove
from watchlist.src.taxonomy_watchlist_vo import WatchlistRequest
from shared.src.taxonomy_sdc_error import WatchlistError, WatchlistUsageError


@pytest.fixture()
def cap_list():
    return CapabilitiesWatchlistList()


@pytest.fixture()
def cap_add():
    return CapabilitiesWatchlistAdd()


@pytest.fixture()
def cap_remove():
    return CapabilitiesWatchlistRemove()


# ─── list ────────────────────────────────────────────────────────────


class TestWatchlistList:
    def test_list_returns_all_entries(self, cap_list, repo_json):
        result = cap_list.list_(WatchlistRequest(action="list"))
        assert result.action == "list"
        assert len(result.entries) == 2
        names = {e["name"] for e in result.entries}
        assert names == {"my-repo", "other-repo"}

    def test_list_filter_returns_single_entry(self, cap_list, repo_json):
        result = cap_list.list_(WatchlistRequest(action="list", repo="my-repo"))
        assert result.action == "list"
        assert len(result.entries) == 1
        assert result.entries[0]["name"] == "my-repo"

    def test_list_filter_no_match_returns_empty(self, cap_list, repo_json):
        result = cap_list.list_(WatchlistRequest(action="list", repo="nope"))
        assert result.action == "list"
        assert result.entries == []


# ─── add ─────────────────────────────────────────────────────────────


class TestWatchlistAdd:
    def test_add_appends_missing_entry(self, cap_add, repo_json):
        result = cap_add.add(
            WatchlistRequest(
                action="add",
                name="new-repo",
                path="/tmp/new-repo",
                url="https://github.com/rakaarwaky/new-repo.git",
                branch="main",
                ci_yaml="ready",
                mergify_yaml="ready",
                release_yaml="need-setup",
            )
        )
        assert result.entry["name"] == "new-repo"
        data = json.loads(repo_json.read_text())
        assert len(data["repos"]) == 3

    def test_add_existing_entry_merges_fields(self, cap_add, repo_json):
        result = cap_add.add(
            WatchlistRequest(
                action="add",
                name="my-repo",
                branch="develop",
            )
        )
        assert result.entry["branch"] == "develop"
        data = json.loads(repo_json.read_text())
        assert len(data["repos"]) == 2


# ─── remove ──────────────────────────────────────────────────────────


class TestWatchlistRemove:
    def test_remove_drops_entry(self, cap_remove, repo_json):
        result = cap_remove.remove(
            WatchlistRequest(action="remove", name="my-repo")
        )
        assert result.removed is True
        data = json.loads(repo_json.read_text())
        assert len(data["repos"]) == 1

    def test_remove_missing_is_noop(self, cap_remove, repo_json):
        result = cap_remove.remove(
            WatchlistRequest(action="remove", name="nope")
        )
        assert result.removed is False
        data = json.loads(repo_json.read_text())
        assert len(data["repos"]) == 2


# ─── trailing-comma loader ───────────────────────────────────────────


class TestTrailingCommaLoader:
    def test_loads_trailing_comma_repo_json(self, cap_list, repo_json_trailing_comma):
        result = cap_list.list_(WatchlistRequest(action="list"))
        assert len(result.entries) == 1
        assert result.entries[0]["name"] == "my-repo"


# ─── error paths ─────────────────────────────────────────────────────


class TestWatchlistErrors:
    def test_unknown_action_raises_usage_error(self, cap_list, repo_json):
        with pytest.raises(WatchlistUsageError) as exc:
            cap_list.list_(WatchlistRequest(action="bogus"))
        assert exc.value.exit_code == 2
        assert "unknown action" in str(exc.value)

    def test_missing_repo_json_raises_watchlist_error(self, cap_list, develop_root):
        with pytest.raises(WatchlistError, match="no repo.json"):
            cap_list.list_(WatchlistRequest(action="list"))
