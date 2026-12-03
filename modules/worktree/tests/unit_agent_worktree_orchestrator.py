"""Unit tests for the worktree orchestrator derivation logic.

Locks in the create/rm derivation so regressions are caught:
- create: branch falls back to name, base_branch empty, force False,
  parent equals the resolved repo.
- rm: repo is resolved via _resolve_repo (not taken directly from request).
"""

from __future__ import annotations

from unittest.mock import MagicMock, patch

from shared.src.utility_sdc_common import bootstrap_ns_roots

bootstrap_ns_roots()

from worktree.src.agent_worktree_orchestrator import WorktreeAgent
from worktree.src.taxonomy_worktree_request import (
    WorktreeRequest,
    WorktreeResult,
)


def test_create_derives_branch_base_branch_force_parent() -> None:
    git_cap = MagicMock()
    manifest_cap = MagicMock()
    manifest_cap.manifest.return_value = WorktreeResult(
        payload={"name": "feat", "repo": "probe-repo", "path": "/x", "branch": "feat"},
        exit_code=0,
    )
    agent = WorktreeAgent(git_cap=git_cap, manifest_cap=manifest_cap)

    with patch(
        "worktree.src.agent_worktree_orchestrator.repo_slug",
        return_value="probe-repo",
    ):
        req = WorktreeRequest(action="create", name="feat")
        result = agent.execute(req)

    assert result.exit_code == 0
    assert result.payload["name"] == "feat"

    # git add sub-request: branch is request.branch (""), base_branch is "", force is False
    add_req = git_cap.git.call_args[0][0]
    assert add_req.branch == ""
    assert add_req.base_branch == ""
    assert add_req.force is False

    # manifest write sub-request: branch is derived (request.branch or name), parent is repo
    write_req = manifest_cap.manifest.call_args[0][0]
    assert write_req.parent == "probe-repo"
    assert write_req.repo == "probe-repo"
    assert write_req.branch == "feat"


def test_create_uses_remote_repo_name_not_folder_name() -> None:
    """Regression: the repo slug comes from the origin remote name, not the
    local toplevel folder name. When the user omits ``--repo``, create must
    call ``repo_slug`` (shared-kernel resolver) and use its result for both
    the manifest and the worktree path.
    """
    git_cap = MagicMock()
    manifest_cap = MagicMock()
    manifest_cap.manifest.return_value = WorktreeResult(
        payload={
            "name": "git-watchlist-schema",
            "repo": "software-development-cli",
            "path": "/home/raka/develop/worktrees/software-development-cli/git-watchlist-schema",
            "branch": "git-watchlist-schema",
        },
        exit_code=0,
    )
    agent = WorktreeAgent(git_cap=git_cap, manifest_cap=manifest_cap)

    with patch(
        "worktree.src.agent_worktree_orchestrator.repo_slug",
        return_value="software-development-cli",
    ) as mocked:
        req = WorktreeRequest(action="create", name="git-watchlist-schema")
        result = agent.execute(req)

    assert result.exit_code == 0
    # repo_slug must be consulted when the request omits --repo.
    mocked.assert_called_once_with()
    # The git add sub-request targets the remote-derived folder, not "tools".
    add_req = git_cap.git.call_args[0][0]
    assert "/worktrees/software-development-cli/git-watchlist-schema" in add_req.path
    # The manifest write records the remote repo name as repo/parent.
    write_req = manifest_cap.manifest.call_args[0][0]
    assert write_req.repo == "software-development-cli"
    assert write_req.parent == "software-development-cli"


def test_rm_resolves_repo_from_git_toplevel() -> None:
    git_cap = MagicMock()
    manifest_cap = MagicMock()
    manifest_cap.manifest.return_value = WorktreeResult(
        payload={"name": "feat", "repo": "probe-repo", "path": "/x", "branch": "feat"},
        exit_code=0,
    )
    agent = WorktreeAgent(git_cap=git_cap, manifest_cap=manifest_cap)

    with patch(
        "worktree.src.agent_worktree_orchestrator.repo_slug",
        return_value="probe-repo",
    ):
        req = WorktreeRequest(action="rm", worktree_id="feat")
        result = agent.execute(req)

    assert result.exit_code == 0
    assert result.payload["name"] == "feat"

    # The manifest read call should use the resolved repo, not ""
    first_call = manifest_cap.manifest.call_args_list[0][0][0]
    assert first_call.repo == "probe-repo"

    # The git remove sub-request should forward force=False (default when --force not passed)
    remove_req = git_cap.git.call_args[0][0]
    assert remove_req.force is False
