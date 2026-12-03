"""E2E tests for the git feature.

Proves: full request lifecycle.
"""

from __future__ import annotations

from git.src.agent_git_orchestrator import AgentGit
from git.src.capabilities_git_checks import CapabilitiesGitChecks
from git.src.capabilities_git_gate import CapabilitiesGitGate
from git.src.capabilities_git_watchlist import CapabilitiesGitWatchlist
from git.src.taxonomy_git_request import GitWatchlistRequest


def _make_orchestrator() -> AgentGit:
    return AgentGit(
        watchlist_cap=CapabilitiesGitWatchlist(),
        checks_cap=CapabilitiesGitChecks(),
        gate_cap=CapabilitiesGitGate(),
    )


class TestGitE2E:
    """Full lifecycle: watchlist list/add/remove."""

    def test_watchlist_list_returns_entries(self, repo_json, isolated_home) -> None:
        agent = _make_orchestrator()
        result = agent.dispatch(GitWatchlistRequest(action="list"))
        assert result.action == "list"
        assert len(result.entries) == 2

    def test_watchlist_add_new_entry(self, repo_json, isolated_home) -> None:
        agent = _make_orchestrator()
        result = agent.dispatch(
            GitWatchlistRequest(
                action="add",
                name="new-repo",
                path="/tmp/new-repo",
                url="https://github.com/rakaarwaky/new-repo.git",
                branch="main",
            )
        )
        assert result.action == "add"
        assert result.entry["name"] == "new-repo"

    def test_watchlist_remove_entry(self, repo_json, isolated_home) -> None:
        agent = _make_orchestrator()
        result = agent.dispatch(
            GitWatchlistRequest(action="remove", name="my-repo")
        )
        assert result.action == "remove"
        assert result.removed is True
