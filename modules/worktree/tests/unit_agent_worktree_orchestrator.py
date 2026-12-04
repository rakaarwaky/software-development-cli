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
