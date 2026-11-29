"""Tests for CapabilitiesWorktreeGit.

Covers the git worktree subprocess capability:
- git-cwd probes the current working tree (toplevel/repo/branch)
- add / remove / list sub-actions drive git worktree
- unknown action -> WorktreeUsageError
- not inside a git repository -> WorktreeError
"""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from shared.src.common.utility_sdc_common import bootstrap_ns_roots

bootstrap_ns_roots()

from shared.src.common.taxonomy_sdc_error import (  # noqa: E402
    WorktreeError,
    WorktreeUsageError,
)
from shared.src.worktree.taxonomy_worktree_request import (  # noqa: E402
    WorktreeRequest,
)

from worktree.src.capabilities_worktree_git import (  # noqa: E402
    CapabilitiesWorktreeGit,
)


# ─── Fixtures ────────────────────────────────────────────────────────


def _git_init(path: Path) -> None:
    subprocess.run(["git", "init"], cwd=path, capture_output=True, check=True)
    subprocess.run(
        ["git", "config", "user.email", "t@t.t"], cwd=path, capture_output=True, check=True
    )
    subprocess.run(
        ["git", "config", "user.name", "t"], cwd=path, capture_output=True, check=True
    )
    (path / "README.md").write_text("hi", encoding="utf-8")
    subprocess.run(["git", "add", "."], cwd=path, capture_output=True, check=True)
    subprocess.run(
        ["git", "commit", "-m", "init"], cwd=path, capture_output=True, check=True
    )


@pytest.fixture()
def git_cap():
    return CapabilitiesWorktreeGit()


@pytest.fixture()
def git_repo(tmp_path, monkeypatch):
    repo = tmp_path / "my-repo"
    repo.mkdir()
    _git_init(repo)
    monkeypatch.chdir(repo)
    return repo


@pytest.fixture()
def not_a_git_repo(tmp_path, monkeypatch):
    plain = tmp_path / "plain"
    plain.mkdir()
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path.parent))
    monkeypatch.chdir(plain)
    return plain


# ─── git-cwd ─────────────────────────────────────────────────────────


class TestGitCwd:
    def test_probes_current_working_tree(self, git_cap, git_repo):
        result = git_cap.git(WorktreeRequest(action="git-cwd"))
        assert result.exit_code == 0
        assert result.payload["repo"] == "my-repo"
        assert result.payload["toplevel"] == str(git_repo)
        # A freshly committed repo is on a branch (not detached).
        assert result.payload["branch"] not in ("", "HEAD")

    def test_not_in_git_repo_raises(self, git_cap, not_a_git_repo):
        with pytest.raises(WorktreeError, match="not inside a git repository"):
            git_cap.git(WorktreeRequest(action="git-cwd"))


# ─── add / list / remove ─────────────────────────────────────────────


class TestAddListRemove:
    def test_add_then_list_then_remove(self, git_cap, git_repo, tmp_path):
        wt_path = tmp_path / "wt-feature"
        add = git_cap.git(
            WorktreeRequest(action="add", path=str(wt_path), branch="feature-x")
        )
        assert add.exit_code == 0

        listing = git_cap.git(WorktreeRequest(action="list"))
        paths = [e["worktree"] for e in listing.payload["worktrees"]]
        assert str(wt_path) in paths

        rm = git_cap.git(WorktreeRequest(action="remove", path=str(wt_path)))
        assert rm.exit_code == 0
        assert not wt_path.exists()

    def test_add_existing_branch_without_force_fails(self, git_cap, git_repo, tmp_path):
        # First add succeeds.
        wt1 = tmp_path / "wt1"
        git_cap.git(WorktreeRequest(action="add", path=str(wt1), branch="dup"))
        # Second add of the same branch fails (git refuses).
        wt2 = tmp_path / "wt2"
        with pytest.raises(WorktreeError, match="git worktree add failed"):
            git_cap.git(WorktreeRequest(action="add", path=str(wt2), branch="dup"))

    def test_remove_force_on_dirty_worktree(self, git_cap, git_repo, tmp_path):
        wt = tmp_path / "wtdirty"
        git_cap.git(WorktreeRequest(action="add", path=str(wt), branch="dirty"))
        # Make the worktree dirty so a plain remove is refused.
        (wt / "untracked.txt").write_text("x", encoding="utf-8")
        with pytest.raises(WorktreeError, match="git worktree remove failed"):
            git_cap.git(WorktreeRequest(action="remove", path=str(wt)))
        res = git_cap.git(
            WorktreeRequest(action="remove", path=str(wt), force=True)
        )
        assert res.exit_code == 0
        assert not wt.exists()


# ─── unknown action ──────────────────────────────────────────────────


class TestUnknownAction:
    def test_unknown_action_raises_usage(self, git_cap):
        with pytest.raises(WorktreeUsageError, match="unsupported action"):
            git_cap.git(WorktreeRequest(action="bogus"))