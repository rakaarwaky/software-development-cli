"""Contract tests for git protocols.

Verifies that git capabilities implement their protocol interfaces:
- IGitWatchlistProtocol
- IGitGhChecksProtocol
- IGitGhGateProtocol
- IGitAggregate
"""

from __future__ import annotations

from shared.src.git.contract_git_aggregate import IGitAggregate
from shared.src.git.contract_git_protocol import (
    IGitGhChecksProtocol,
    IGitGhGateProtocol,
    IGitWatchlistProtocol,
)


class TestIGitWatchlistProtocol:
    """IGitWatchlistProtocol contract: watchlist method exists."""

    def test_capabilities_git_watchlist_implements_protocol(self) -> None:
        from git.src.capabilities_git_watchlist import CapabilitiesGitWatchlist

        cap = CapabilitiesGitWatchlist()
        assert isinstance(cap, IGitWatchlistProtocol)

    def test_capabilities_git_watchlist_has_watchlist_method(self) -> None:
        from git.src.capabilities_git_watchlist import CapabilitiesGitWatchlist

        cap = CapabilitiesGitWatchlist()
        assert hasattr(cap, "watchlist")
        assert callable(cap.watchlist)


class TestIGitGhChecksProtocol:
    """IGitGhChecksProtocol contract: checks method exists."""

    def test_capabilities_git_checks_implements_protocol(self) -> None:
        from git.src.capabilities_git_checks import CapabilitiesGitChecks

        cap = CapabilitiesGitChecks()
        assert isinstance(cap, IGitGhChecksProtocol)

    def test_capabilities_git_checks_has_checks_method(self) -> None:
        from git.src.capabilities_git_checks import CapabilitiesGitChecks

        cap = CapabilitiesGitChecks()
        assert hasattr(cap, "checks")
        assert callable(cap.checks)


class TestIGitGhGateProtocol:
    """IGitGhGateProtocol contract: gate method exists."""

    def test_capabilities_git_gate_implements_protocol(self) -> None:
        from git.src.capabilities_git_gate import CapabilitiesGitGate

        cap = CapabilitiesGitGate()
        assert isinstance(cap, IGitGhGateProtocol)

    def test_capabilities_git_gate_has_gate_method(self) -> None:
        from git.src.capabilities_git_gate import CapabilitiesGitGate

        cap = CapabilitiesGitGate()
        assert hasattr(cap, "gate")
        assert callable(cap.gate)


class TestIGitAggregate:
    """IGitAggregate contract: dispatch method exists."""

    def test_agent_git_implements_aggregate(self) -> None:
        from git.src.agent_git_orchestrator import AgentGit
        from git.src.capabilities_git_checks import CapabilitiesGitChecks
        from git.src.capabilities_git_gate import CapabilitiesGitGate
        from git.src.capabilities_git_watchlist import CapabilitiesGitWatchlist

        agent = AgentGit(
            watchlist_cap=CapabilitiesGitWatchlist(),
            checks_cap=CapabilitiesGitChecks(),
            gate_cap=CapabilitiesGitGate(),
        )
        assert isinstance(agent, IGitAggregate)

    def test_agent_git_has_dispatch_method(self) -> None:
        from git.src.agent_git_orchestrator import AgentGit
        from git.src.capabilities_git_checks import CapabilitiesGitChecks
        from git.src.capabilities_git_gate import CapabilitiesGitGate
        from git.src.capabilities_git_watchlist import CapabilitiesGitWatchlist

        agent = AgentGit(
            watchlist_cap=CapabilitiesGitWatchlist(),
            checks_cap=CapabilitiesGitChecks(),
            gate_cap=CapabilitiesGitGate(),
        )
        assert hasattr(agent, "dispatch")
        assert callable(agent.dispatch)


class TestRootContainerContract:
    """Root container exposes IGitAggregate."""

    def test_create_git_feature_returns_aggregate(self) -> None:
        from git.src.root_git_container import create_git_feature

        feature = create_git_feature()
        assert isinstance(feature, IGitAggregate)
