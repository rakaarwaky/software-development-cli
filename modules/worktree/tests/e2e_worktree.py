"""E2E tests for the worktree feature.

Proves: full request lifecycle.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from shared.src.worktree.taxonomy_worktree_request import WorktreeRequest


def _make_orchestrator():
    from worktree.src.capabilities_worktree_git import CapabilitiesWorktreeGit
    from worktree.src.capabilities_worktree_manifest import CapabilitiesWorktreeManifest
    from worktree.src.agent_worktree_orchestrator import WorktreeAgent

    return WorktreeAgent(
        git_cap=CapabilitiesWorktreeGit(),
        manifest_cap=CapabilitiesWorktreeManifest(),
    )


class TestWorktreeE2E:
    """Full lifecycle: create -> ls -> rm."""

    def test_create_list_rm_cycle(self, git_repo, tmp_path) -> None:
        agent = _make_orchestrator()
        wt_path = tmp_path / "wt-lifecycle"
        add = agent.execute(
            WorktreeRequest(action="add", path=str(wt_path), branch="lifecycle")
        )
        assert add.exit_code == 0

        ls = agent.execute(WorktreeRequest(action="ls"))
        assert ls.exit_code == 0
        paths = [e["worktree"] for e in ls.payload["worktrees"]]
        assert str(wt_path) in paths

        rm = agent.execute(WorktreeRequest(action="remove", path=str(wt_path)))
        assert rm.exit_code == 0
        assert not wt_path.exists()

    def test_git_cwd_full_lifecycle(self, git_repo) -> None:
        agent = _make_orchestrator()
        result = agent.execute(WorktreeRequest(action="git-cwd"))
        assert result.exit_code == 0
        assert result.payload["repo"] == "my-repo"