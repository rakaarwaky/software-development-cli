"""Acceptance tests for the git feature.

Proves: business requirement met.
"""

from __future__ import annotations

import pytest
from git.src.capabilities_git_checks import CapabilitiesGitChecks
from git.src.capabilities_git_gate import CapabilitiesGitGate
from git.src.capabilities_git_watchlist import CapabilitiesGitWatchlist
from git.src.taxonomy_git_request import (
    GitChecksRequest,
    GitGateRequest,
    GitWatchlistRequest,
)
from shared.src.taxonomy_sdc_error import GitUsageError


class TestFRGIT001Acceptance:
    """FR-GIT-001: Watchlist read/write — business requirement met."""

    def test_list_returns_all_entries(self) -> None:
        cap = CapabilitiesGitWatchlist()
        result = cap.watchlist(GitWatchlistRequest(action="list"))
        assert result.action == "list"
        assert len(result.entries) >= 2

    def test_get_existing_entry_returns_data(self) -> None:
        cap = CapabilitiesGitWatchlist()
        result = cap.watchlist(
            GitWatchlistRequest(action="get", owner="rakaarwaky", name="my-repo")
        )
        assert result.entry["name"] == "my-repo"

    def test_remove_drops_entry(self) -> None:
        cap = CapabilitiesGitWatchlist()
        result = cap.watchlist(
            GitWatchlistRequest(action="remove", owner="rakaarwaky", name="my-repo")
        )
        assert result.removed is True


class TestFRGIT002Acceptance:
    """FR-GIT-002: GitHub PR checks verdict — business requirement met."""

    def test_checks_all_passing_is_green(self) -> None:
        cap = CapabilitiesGitChecks()
        result = cap.checks(
            GitChecksRequest(
                pr=42,
                rollup=[
                    {"status": "COMPLETED", "conclusion": "SUCCESS"},
                    {"status": "COMPLETED", "conclusion": "NEUTRAL"},
                ],
            )
        )
        assert result.state == "green"

    def test_checks_failing_is_red(self) -> None:
        cap = CapabilitiesGitChecks()
        result = cap.checks(
            GitChecksRequest(
                pr=42,
                rollup=[
                    {"status": "COMPLETED", "conclusion": "FAILURE"},
                ],
            )
        )
        assert result.state == "red"


class TestFRGIT003Acceptance:
    """FR-GIT-003: Author gate — business requirement met."""

    def test_matching_author_is_ok(self) -> None:
        cap = CapabilitiesGitGate()
        result = cap.gate(GitGateRequest(pr=42, author="rakaarwaky"))
        assert result.ok is True

    def test_mismatched_author_is_refused(self) -> None:
        cap = CapabilitiesGitGate()
        result = cap.gate(GitGateRequest(pr=42))
        assert result.ok is False


class TestGitUsageError:
    """Git usage error path — exit code 2 contract."""

    def test_unknown_action_raises_usage_error(self) -> None:
        with pytest.raises(GitUsageError):
            CapabilitiesGitWatchlist().watchlist(GitWatchlistRequest(action="bogus"))
