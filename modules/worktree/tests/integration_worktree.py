"""Integration tests for worktree module and DI wiring.

Proves: module / crate / package + DI wiring.
"""

from __future__ import annotations

from unittest.mock import MagicMock

from cli.src.surface_sdc_command import reset_capabilities, set_capabilities
from worktree.src.agent_worktree_orchestrator import WorktreeAgent
from worktree.src.capabilities_worktree_coordinator import (
    CapabilitiesWorktreeCoordinator,
)
from worktree.src.contract_worktree_aggregate import IWorktreeAggregate

from modules.worktree.src.capabilities_worktree_git import CapabilitiesWorktreeGit
from modules.worktree.src.capabilities_worktree_manifest import (
    CapabilitiesWorktreeManifest,
)


class TestWorktreeDIWiring:
    """Worktree capabilities wired through root container and surface."""

    def test_root_container_wires_all_capabilities(self) -> None:
        from modules.worktree.src.root_worktree_container import WorktreeContainer

        container = WorktreeContainer()
        assert isinstance(container.aggregate, IWorktreeAggregate)

    def test_set_capabilities_accepts_worktree_aggregate(self) -> None:
        reset_capabilities()
        git_cap = CapabilitiesWorktreeGit()
        manifest_cap = CapabilitiesWorktreeManifest()
        worktree = WorktreeAgent(
            git_cap=git_cap,
            capabilities=CapabilitiesWorktreeCoordinator(git_cap=git_cap, manifest_cap=manifest_cap),
        )
        set_capabilities(
            host=MagicMock(),
            memory=MagicMock(),
            planner=MagicMock(),
            watchlist=MagicMock(),
            worktree=worktree,
        )

    def test_root_container_create_worktree_feature_is_callable(self) -> None:
        from modules.worktree.src.root_worktree_container import create_worktree_feature

        feature = create_worktree_feature()
        assert callable(getattr(feature, "execute", None))
