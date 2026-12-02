"""Tests for CapabilitiesWorktreeManifest.

Covers the JSON manifest capability:
- write persists a manifest at ~/develop/worktrees/<repo>/worktrees/<name>.json
- read round-trips the manifest
- set-status transitions active <-> idle
- remove deletes the manifest
- ls lists manifests (optionally filtered by repo)
- missing / malformed manifest -> WorktreeSpecError
- unknown action -> WorktreeUsageError
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from shared.src.utility_sdc_common import bootstrap_ns_roots

bootstrap_ns_roots()

from shared.src.taxonomy_sdc_constant import (
    WORKTREE_STATUS_ACTIVE,
    WORKTREE_STATUS_IDLE,
)
from shared.src.taxonomy_sdc_error import (
    WorktreeSpecError,
    WorktreeUsageError,
)
from worktree.src.capabilities_worktree_manifest import (
    CapabilitiesWorktreeManifest,
)
from worktree.src.taxonomy_worktree_request import (
    WorktreeRequest,
)

# ─── Fixtures ────────────────────────────────────────────────────────


@pytest.fixture()
def manifest_cap():
    return CapabilitiesWorktreeManifest()


@pytest.fixture()
def isolated_home(tmp_path, monkeypatch):
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    return tmp_path


def _write_req(**kw) -> WorktreeRequest:
    base = {
        "action": "write",
        "repo": "my-repo",
        "name": "feature-a",
        "path": "/tmp/wt/feature-a",
        "branch": "feature-a",
    }
    base.update(kw)
    return WorktreeRequest(**base)


# ─── write / read ────────────────────────────────────────────────────


class TestWriteRead:
    def test_write_persists_manifest(self, manifest_cap, isolated_home):
        result = manifest_cap.manifest(_write_req())
        assert result.exit_code == 0
        expected = (
            isolated_home
            / "develop"
            / "worktrees"
            / "my-repo"
            / "worktrees"
            / "feature-a.json"
        )
        assert expected.is_file()
        data = json.loads(expected.read_text(encoding="utf-8"))
        assert data["name"] == "feature-a"
        assert data["repo"] == "my-repo"
        assert data["path"] == "/tmp/wt/feature-a"
        assert data["branch"] == "feature-a"
        assert data["status"] == WORKTREE_STATUS_ACTIVE
        assert data["created_at"]  # non-empty timestamp

    def test_read_round_trips(self, manifest_cap, isolated_home):
        manifest_cap.manifest(_write_req())
        result = manifest_cap.manifest(
            WorktreeRequest(action="read", repo="my-repo", name="feature-a")
        )
        assert result.payload["name"] == "feature-a"
        assert result.payload["branch"] == "feature-a"

    def test_read_missing_raises_spec(self, manifest_cap, isolated_home):
        with pytest.raises(WorktreeSpecError, match="manifest not found"):
            manifest_cap.manifest(
                WorktreeRequest(action="read", repo="my-repo", name="ghost")
            )

    def test_malformed_manifest_raises_spec(self, manifest_cap, isolated_home):
        path = (
            isolated_home
            / "develop"
            / "worktrees"
            / "my-repo"
            / "worktrees"
            / "bad.json"
        )
        path.parent.mkdir(parents=True)
        path.write_text("{not json", encoding="utf-8")
        with pytest.raises(WorktreeSpecError, match="invalid JSON"):
            manifest_cap.manifest(
                WorktreeRequest(action="read", repo="my-repo", name="bad")
            )

    def test_missing_required_field_raises_spec(self, manifest_cap, isolated_home):
        path = (
            isolated_home
            / "develop"
            / "worktrees"
            / "my-repo"
            / "worktrees"
            / "incomplete.json"
        )
        path.parent.mkdir(parents=True)
        path.write_text(json.dumps({"name": "x"}), encoding="utf-8")
        with pytest.raises(WorktreeSpecError, match="missing required field"):
            manifest_cap.manifest(
                WorktreeRequest(action="read", repo="my-repo", name="incomplete")
            )


# ─── status transitions ──────────────────────────────────────────────


class TestStatusTransitions:
    def test_set_status_idle_then_active(self, manifest_cap, isolated_home):
        manifest_cap.manifest(_write_req())
        idle = manifest_cap.manifest(
            WorktreeRequest(
                action="set-status",
                repo="my-repo",
                name="feature-a",
                status=WORKTREE_STATUS_IDLE,
            )
        )
        assert idle.payload["status"] == WORKTREE_STATUS_IDLE

        active = manifest_cap.manifest(
            WorktreeRequest(
                action="set-status",
                repo="my-repo",
                name="feature-a",
                status=WORKTREE_STATUS_ACTIVE,
            )
        )
        assert active.payload["status"] == WORKTREE_STATUS_ACTIVE

    def test_invalid_status_raises_spec(self, manifest_cap, isolated_home):
        manifest_cap.manifest(_write_req())
        with pytest.raises(WorktreeSpecError, match="invalid status"):
            manifest_cap.manifest(
                WorktreeRequest(
                    action="set-status",
                    repo="my-repo",
                    name="feature-a",
                    status="bogus",
                )
            )


# ─── remove ──────────────────────────────────────────────────────────


class TestRemove:
    def test_remove_deletes_manifest(self, manifest_cap, isolated_home):
        manifest_cap.manifest(_write_req())
        removed = manifest_cap.manifest(
            WorktreeRequest(action="remove", repo="my-repo", name="feature-a")
        )
        assert removed.payload["name"] == "feature-a"
        expected = (
            isolated_home
            / "develop"
            / "worktrees"
            / "my-repo"
            / "worktrees"
            / "feature-a.json"
        )
        assert not expected.exists()

    def test_remove_missing_raises_spec(self, manifest_cap, isolated_home):
        with pytest.raises(WorktreeSpecError, match="manifest not found"):
            manifest_cap.manifest(
                WorktreeRequest(action="remove", repo="my-repo", name="ghost")
            )


# ─── ls ──────────────────────────────────────────────────────────────


class TestList:
    def test_ls_lists_all_manifests(self, manifest_cap, isolated_home):
        manifest_cap.manifest(_write_req(name="a"))
        manifest_cap.manifest(_write_req(name="b", path="/tmp/wt/b"))
        result = manifest_cap.manifest(WorktreeRequest(action="ls"))
        names = {w["name"] for w in result.payload["worktrees"]}
        assert names == {"a", "b"}
        assert result.payload["count"] == 2

    def test_ls_filters_by_repo(self, manifest_cap, isolated_home):
        manifest_cap.manifest(_write_req(repo="r1", name="a"))
        manifest_cap.manifest(_write_req(repo="r2", name="b"))
        result = manifest_cap.manifest(WorktreeRequest(action="ls", repo="r1"))
        names = {w["name"] for w in result.payload["worktrees"]}
        assert names == {"a"}

    def test_ls_empty_when_no_root(self, manifest_cap, isolated_home):
        result = manifest_cap.manifest(WorktreeRequest(action="ls"))
        assert result.payload == {"worktrees": [], "count": 0}


# ─── unknown action ──────────────────────────────────────────────────


class TestUnknownAction:
    def test_unknown_action_raises_usage(self, manifest_cap):
        with pytest.raises(WorktreeUsageError, match="unsupported action"):
            manifest_cap.manifest(WorktreeRequest(action="bogus"))
