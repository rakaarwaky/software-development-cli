"""E2E tests for the worktree feature.

Proves: full request lifecycle.
"""

from __future__ import annotations

from worktree.src.taxonomy_worktree_request import WorktreeRequest


def _make_orchestrator():
    from worktree.src.agent_worktree_orchestrator import WorktreeAgent
    from worktree.src.capabilities_worktree_coordinator import (
        CapabilitiesWorktreeCoordinator,
    )
    from worktree.src.capabilities_worktree_git import CapabilitiesWorktreeGit
    from worktree.src.capabilities_worktree_manifest import CapabilitiesWorktreeManifest

    git_cap = CapabilitiesWorktreeGit()
    manifest_cap = CapabilitiesWorktreeManifest()
    return WorktreeAgent(
        git_cap=git_cap,
        capabilities=CapabilitiesWorktreeCoordinator(git_cap=git_cap, manifest_cap=manifest_cap),
    )


class TestWorktreeE2E:
    """Full lifecycle: create -> ls -> rm."""

    def test_create_list_rm_cycle(self, git_repo, tmp_path, monkeypatch) -> None:
        agent = _make_orchestrator()
        # Patch worktree_root in both coordinator and utility_worktree_helper so
        # the manifest lands under tmp_path, not ~/develop.
        monkeypatch.setattr(
            "worktree.src.capabilities_worktree_coordinator.worktree_root",
            lambda: tmp_path,
        )
        monkeypatch.setattr(
            "worktree.src.utility_worktree_helper.worktree_root",
            lambda: tmp_path,
        )
        # The create verb derives the path as <worktree_root>/<repo>/worktrees/<name>.
        expected_path = str(tmp_path / "my-repo" / "worktrees" / "lifecycle")
        add = agent.execute(WorktreeRequest(action="create", name="lifecycle"))
        assert add.exit_code == 0

        ls = agent.execute(WorktreeRequest(action="ls", repo="my-repo"))
        assert ls.exit_code == 0
        paths = [e["path"] for e in ls.payload["worktrees"]]
        assert expected_path in paths

        rm = agent.execute(WorktreeRequest(action="rm", name="lifecycle"))
        assert rm.exit_code == 0

    def test_create_is_idempotent(self, git_repo, tmp_path, monkeypatch) -> None:
        """Calling create twice for the same name returns the existing manifest
        the second time without raising a git error."""
        agent = _make_orchestrator()
        monkeypatch.setattr(
            "worktree.src.capabilities_worktree_coordinator.worktree_root",
            lambda: tmp_path,
        )
        monkeypatch.setattr(
            "worktree.src.utility_worktree_helper.worktree_root",
            lambda: tmp_path,
        )
        first = agent.execute(WorktreeRequest(action="create", name="idem"))
        assert first.exit_code == 0

        second = agent.execute(WorktreeRequest(action="create", name="idem"))
        assert second.exit_code == 0
        # Second call returns the same manifest path (no git mutation).
        assert second.payload["path"] == first.payload["path"]
