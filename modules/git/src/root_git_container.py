"""Git composition root — wires the git capabilities into AgentGit."""

from __future__ import annotations

from shared.src.git.contract_git_aggregate import IGitAggregate

from modules.git.src.agent_git_orchestrator import AgentGit
from modules.git.src.capabilities_git_gh import CapabilitiesGitGh
from modules.git.src.capabilities_git_watchlist import CapabilitiesGitWatchlist


class GitContainer:
    """Construct the git capabilities and orchestrator (wiring only)."""

    def __init__(self) -> None:
        gh = CapabilitiesGitGh()
        self._orchestrator = AgentGit(
            watchlist_cap=CapabilitiesGitWatchlist(),
            checks_cap=gh,
            gate_cap=gh,
        )

    @property
    def aggregate(self) -> IGitAggregate:
        return self._orchestrator


def create_git_feature() -> IGitAggregate:
    """Fully-wired git feature aggregate (factory for entry / DI)."""
    return GitContainer().aggregate