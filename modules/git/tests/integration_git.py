"""Integration tests for git module and DI wiring.

Proves: module / crate / package + DI wiring.
"""

from __future__ import annotations

from unittest.mock import MagicMock

from cli.src.surface_sdc_command import reset_capabilities, set_capabilities
from git.src.agent_git_orchestrator import AgentGit
from git.src.capabilities_git_checks import CapabilitiesGitChecks
from git.src.capabilities_git_gate import CapabilitiesGitGate
from git.src.capabilities_git_watchlist import CapabilitiesGitWatchlist
from shared.src.git.contract_git_aggregate import IGitAggregate


class TestGitDIWiring:
    """Git capabilities wired through root container and surface."""

    def test_root_container_wires_all_capabilities(self) -> None:
        from git.src.root_git_container import GitContainer

        container = GitContainer()
        assert isinstance(container.aggregate, IGitAggregate)

    def test_set_capabilities_accepts_git_aggregate(self) -> None:
        reset_capabilities()
        git = AgentGit(
            watchlist_cap=CapabilitiesGitWatchlist(),
            checks_cap=CapabilitiesGitChecks(),
            gate_cap=CapabilitiesGitGate(),
        )
        set_capabilities(
            host=MagicMock(),
            memory=MagicMock(),
            planner=MagicMock(),
            git=git,
        )

    def test_root_container_create_git_feature_is_callable(self) -> None:
        from git.src.root_git_container import create_git_feature

        feature = create_git_feature()
        assert callable(getattr(feature, "dispatch", None))
