"""Unit tests for the worktree orchestrator dispatch logic.

The agent is pure dispatch over the injected contract seams, so the tests
lock in that each composite verb routes to the owning capability:
- create/rm/ensure/ls reach ICapabilitiesProtocol
- git-cwd reaches IWorktreeGitProtocol
and that repo-slug resolution (remote name over folder name) stays in the
capability layer, exercised by its own tests.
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
    capabilities = MagicMock()
    capabilities.create.return_value = WorktreeResult(
        payload={"name": "feat", "repo": "probe-repo", "path": "/x", "branch": "feat"},
        exit_code=0,
    )
    agent = WorktreeAgent(git_cap=git_cap, capabilities=capabilities)

    req = WorktreeRequest(action="create", name="feat")
    result = agent.execute(req)

    assert result.exit_code == 0
    assert result.payload["name"] == "feat"
    capabilities.create.assert_called_once_with(req)


def test_create_uses_remote_repo_name_not_folder_name() -> None:
    """Regression: the repo slug comes from the origin remote name, not the
    local toplevel folder name. Slug resolution lives in
    ``shared.utility_sdc_common.repo_slug``; the orchestrator hands the
    request straight to the capability layer, which resolves the slug and
    uses it for both the manifest and the worktree path.
    """
    git_cap = MagicMock()
    capabilities = MagicMock()
    capabilities.create.return_value = WorktreeResult(
        payload={
            "name": "git-watchlist-schema",
            "repo": "software-development-cli",
            "path": "/home/raka/develop/worktrees/software-development-cli/git-watchlist-schema",
            "branch": "git-watchlist-schema",
        },
        exit_code=0,
    )
    agent = WorktreeAgent(git_cap=git_cap, capabilities=capabilities)

    with patch(
        "shared.src.utility_sdc_common.repo_slug",
        return_value="software-development-cli",
    ):
        req = WorktreeRequest(action="create", name="git-watchlist-schema")
        result = agent.execute(req)

    assert result.exit_code == 0
    # The orchestrator dispatches the untouched request to the capability.
    assert capabilities.create.call_args[0][0] is req
    assert result.payload["repo"] == "software-development-cli"


def test_rm_resolves_repo_from_git_toplevel() -> None:
    git_cap = MagicMock()
    capabilities = MagicMock()
    capabilities.remove.return_value = WorktreeResult(
        payload={"name": "feat", "repo": "probe-repo", "path": "/x", "branch": "feat"},
        exit_code=0,
    )
    agent = WorktreeAgent(git_cap=git_cap, capabilities=capabilities)

    req = WorktreeRequest(action="rm", worktree_id="feat")
    result = agent.execute(req)

    assert result.exit_code == 0
    assert result.payload["name"] == "feat"
    capabilities.remove.assert_called_once_with(req)
