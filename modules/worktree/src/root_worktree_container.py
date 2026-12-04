"""Worktree composition root — wires git + manifest capabilities into WorktreeAgent."""

from __future__ import annotations

from worktree.src.contract_worktree_aggregate import IWorktreeAggregate

from modules.worktree.src.agent_worktree_orchestrator import WorktreeAgent
from modules.worktree.src.capabilities_worktree_coordinator import (
    CapabilitiesWorktreeCoordinator,
)
from modules.worktree.src.capabilities_worktree_git import CapabilitiesWorktreeGit
from modules.worktree.src.capabilities_worktree_manifest import (
    CapabilitiesWorktreeManifest,
)


class WorktreeContainer:
    """Construct the worktree capabilities and orchestrator (wiring only)."""

    def __init__(self) -> None:
        git_cap = CapabilitiesWorktreeGit()
        manifest_cap = CapabilitiesWorktreeManifest()
        self._orchestrator = WorktreeAgent(
            git_cap=git_cap,
            capabilities=CapabilitiesWorktreeCoordinator(
                git_cap=git_cap, manifest_cap=manifest_cap
            ),
        )

    @property
    def aggregate(self) -> IWorktreeAggregate:
        return self._orchestrator


def create_worktree_feature() -> IWorktreeAggregate:
    """Fully-wired worktree feature aggregate (factory for entry / DI)."""
    return WorktreeContainer().aggregate
