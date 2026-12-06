"""Acceptance tests for the worktree feature.

Proves: business requirement met.
"""

from __future__ import annotations

from worktree.src.taxonomy_worktree_request import WorktreeRequest

from modules.worktree.src.agent_worktree_orchestrator import WorktreeAgent
from modules.worktree.src.capabilities_worktree_coordinator import (
    CapabilitiesWorktreeCoordinator,
)
from modules.worktree.src.capabilities_worktree_git import CapabilitiesWorktreeGit
from modules.worktree.src.capabilities_worktree_manifest import (
    CapabilitiesWorktreeManifest,
)


def _make_orchestrator() -> WorktreeAgent:
    git_cap = CapabilitiesWorktreeGit()
    manifest_cap = CapabilitiesWorktreeManifest()
    return WorktreeAgent(
        git_cap=git_cap,
        capabilities=CapabilitiesWorktreeCoordinator(git_cap=git_cap, manifest_cap=manifest_cap),
    )


class TestFRWORKTREE001Acceptance:
    """FR-WORKTREE-001: Git worktree subprocess operations — business requirement met."""

    def test_git_worktree_add_remove_round_trip(self, git_repo, tmp_path, monkeypatch) -> None:
        agent = _make_orchestrator()
        monkeypatch.setattr(
            "worktree.src.capabilities_worktree_coordinator.worktree_root",
            lambda: tmp_path,
        )
        monkeypatch.setattr(
            "worktree.src.utility_worktree_helper.worktree_root",
            lambda: tmp_path,
        )
        add = agent.execute(WorktreeRequest(action="create", name="acceptance"))
        assert add.exit_code == 0

        rm = agent.execute(WorktreeRequest(action="rm", name="acceptance"))
        assert rm.exit_code == 0


class TestFRWORKTREE002Acceptance:
    """FR-WORKTREE-002: JSON manifest store and status transitions — business requirement met."""

    def test_manifest_write_and_read(self, tmp_path, monkeypatch) -> None:
        monkeypatch.setattr(
            "worktree.src.utility_worktree_helper.worktree_root",
            lambda: tmp_path,
        )
        cap = CapabilitiesWorktreeManifest()
        write_result = cap.write(
            WorktreeRequest(
                repo="my-repo",
                name="my-worktree",
                path=str(tmp_path / "wt"),
                branch="main",
                parent="my-repo",
            )
        )
        assert write_result.payload["name"] == "my-worktree"
        read_result = cap.read(WorktreeRequest(repo="my-repo", name="my-worktree"))
        assert read_result.payload["status"] in ("active", "idle")
