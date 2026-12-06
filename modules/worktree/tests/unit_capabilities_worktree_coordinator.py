"""Tests for CapabilitiesWorktreeCoordinator.remove().

Pins the two contract-level behaviors the coordinator must hold:
- a missing manifest is a usage error (WorktreeUsageError, exit 2),
  detected by a direct existence check before the raising read seam;
- the git remove honors request.force (forwarded, not hard-coded).
"""

from __future__ import annotations

from unittest.mock import MagicMock, patch

from shared.src.utility_sdc_common import bootstrap_ns_roots

bootstrap_ns_roots()

from shared.src.taxonomy_sdc_error import WorktreeUsageError
from worktree.src.capabilities_worktree_coordinator import (
    CapabilitiesWorktreeCoordinator,
)
from worktree.src.taxonomy_worktree_request import (
    WorktreeRequest,
    WorktreeResult,
)

_COORD = "worktree.src.capabilities_worktree_coordinator"


def test_worktree_request_force_defaults_true() -> None:
    """UIUX-S5-001: the contract-level default is a destructive force remove."""
    assert WorktreeRequest().force is True


def _make_coord() -> tuple[CapabilitiesWorktreeCoordinator, MagicMock, MagicMock]:
    git_cap = MagicMock()
    manifest_cap = MagicMock()
    coord = CapabilitiesWorktreeCoordinator(git_cap=git_cap, manifest_cap=manifest_cap)
    return coord, git_cap, manifest_cap


def _fake_manifest_path(exists: bool):
    """A stand-in for ``manifest_path``'s return value with a settable
    ``exists()`` (a real ``Path``'s ``exists`` is read-only under patch)."""
    target = MagicMock()
    target.exists.return_value = exists
    target.__str__ = lambda self: "my-repo/worktrees/ghost.json"
    return target


def test_remove_missing_manifest_raises_usage_error() -> None:
    """A missing manifest is a usage error (exit 2), not a spec error (exit 4)."""
    coord, _git, _man = _make_coord()
    with patch(f"{_COORD}.manifest_path", return_value=_fake_manifest_path(False)):
        with patch.object(coord, "_resolve_repo", return_value="my-repo"):
            try:
                coord.remove(WorktreeRequest(action="rm", name="ghost"))
            except WorktreeUsageError as exc:
                assert exc.exit_code == 2
                assert "manifest not found: ghost" in str(exc)
                assert "(repo: my-repo)" in str(exc)
            else:
                raise AssertionError("expected WorktreeUsageError")


def _remove_present_manifest(
    coord: CapabilitiesWorktreeCoordinator,
    git_cap: MagicMock,
    manifest_cap: MagicMock,
    force: bool,
) -> None:
    """Drive remove() over a present manifest; assert git.remove got force."""
    manifest_payload = {
        "name": "feat",
        "repo": "my-repo",
        "path": "/tmp/wt/feat",
        "branch": "feat",
    }
    manifest_cap.read.return_value = WorktreeResult(
        payload=manifest_payload, exit_code=0
    )
    manifest_cap.remove.return_value = WorktreeResult(
        payload=manifest_payload, exit_code=0
    )
    with patch(f"{_COORD}.manifest_path", return_value=_fake_manifest_path(True)):
        with patch.object(coord, "_resolve_repo", return_value="my-repo"):
            coord.remove(WorktreeRequest(action="rm", name="feat", force=force))
    git_cap.remove.assert_called_once_with(
        WorktreeRequest(path="/tmp/wt/feat", force=force)
    )


def test_remove_forwards_force_true_to_git() -> None:
    coord, git_cap, manifest_cap = _make_coord()
    _remove_present_manifest(coord, git_cap, manifest_cap, force=True)


def test_remove_forwards_force_false_to_git() -> None:
    coord, git_cap, manifest_cap = _make_coord()
    _remove_present_manifest(coord, git_cap, manifest_cap, force=False)
