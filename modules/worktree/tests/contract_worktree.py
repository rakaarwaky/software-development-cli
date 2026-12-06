"""Contract tests for worktree protocols.

Verifies that worktree capabilities implement their protocol interfaces:
- IWorktreeGitProtocol
- IWorktreeManifestProtocol
- ICapabilitiesProtocol
- IWorktreeAggregate
"""

from __future__ import annotations

from worktree.src.contract_worktree_aggregate import IWorktreeAggregate
from worktree.src.contract_worktree_protocol import (
    ICapabilitiesProtocol,
    IWorktreeGitProtocol,
    IWorktreeManifestProtocol,
)


def _make_capabilities():
    from worktree.src.capabilities_worktree_coordinator import (
        CapabilitiesWorktreeCoordinator,
    )
    from worktree.src.capabilities_worktree_git import CapabilitiesWorktreeGit
    from worktree.src.capabilities_worktree_manifest import (
        CapabilitiesWorktreeManifest,
    )

    git_cap = CapabilitiesWorktreeGit()
    manifest_cap = CapabilitiesWorktreeManifest()
    return CapabilitiesWorktreeCoordinator(git_cap=git_cap, manifest_cap=manifest_cap)


def _make_agent():
    from worktree.src.agent_worktree_orchestrator import WorktreeAgent
    from worktree.src.capabilities_worktree_git import CapabilitiesWorktreeGit

    git_cap = CapabilitiesWorktreeGit()
    return WorktreeAgent(git_cap=git_cap, capabilities=_make_capabilities())


class TestIWorktreeGitProtocol:
    """IWorktreeGitProtocol contract: typed git methods exist."""

    def test_capabilities_worktree_git_implements_protocol(self) -> None:
        from worktree.src.capabilities_worktree_git import CapabilitiesWorktreeGit

        cap = CapabilitiesWorktreeGit()
        assert isinstance(cap, IWorktreeGitProtocol)

    def test_capabilities_worktree_git_has_git_methods(self) -> None:
        from worktree.src.capabilities_worktree_git import CapabilitiesWorktreeGit

        cap = CapabilitiesWorktreeGit()
        for method in ("add", "remove", "list_worktrees"):
            assert hasattr(cap, method)
            assert callable(getattr(cap, method))


class TestIWorktreeManifestProtocol:
    """IWorktreeManifestProtocol contract: typed manifest methods exist."""

    def test_capabilities_worktree_manifest_implements_protocol(self) -> None:
        from worktree.src.capabilities_worktree_manifest import (
            CapabilitiesWorktreeManifest,
        )

        cap = CapabilitiesWorktreeManifest()
        assert isinstance(cap, IWorktreeManifestProtocol)

    def test_capabilities_worktree_manifest_has_manifest_methods(self) -> None:
        from worktree.src.capabilities_worktree_manifest import (
            CapabilitiesWorktreeManifest,
        )

        cap = CapabilitiesWorktreeManifest()
        for method in ("ls", "write", "read", "remove", "set_status"):
            assert hasattr(cap, method)
            assert callable(getattr(cap, method))


class TestICapabilitiesProtocol:
    """ICapabilitiesProtocol contract: composite operations exist."""

    def test_capabilities_worktree_implements_protocol(self) -> None:
        cap = _make_capabilities()
        assert isinstance(cap, ICapabilitiesProtocol)

    def test_capabilities_worktree_has_composite_methods(self) -> None:
        cap = _make_capabilities()
        assert hasattr(cap, "create")
        assert hasattr(cap, "remove")
        assert hasattr(cap, "ls")


class TestIWorktreeAggregate:
    """IWorktreeAggregate contract: execute method exists."""

    def test_agent_worktree_orchestrator_implements_aggregate(self) -> None:
        agent = _make_agent()
        assert isinstance(agent, IWorktreeAggregate)

    def test_agent_worktree_orchestrator_has_execute_method(self) -> None:
        agent = _make_agent()
        assert hasattr(agent, "execute")
        assert callable(agent.execute)


class TestRootContainerContract:
    """Root container exposes IWorktreeAggregate."""

    def test_create_worktree_feature_returns_aggregate(self) -> None:
        from worktree.src.root_worktree_container import create_worktree_feature

        feature = create_worktree_feature()
        assert isinstance(feature, IWorktreeAggregate)
