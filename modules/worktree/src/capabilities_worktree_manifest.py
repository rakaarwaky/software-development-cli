"""Worktree manifest capability (AES capabilities layer).

Implements IWorktreeManifestProtocol: reads and writes the JSON manifest
under ``~/develop/<repo>/worktrees/<name>.json`` and applies status
transitions (active/idle). The manifest replaces Orca's catalog store for
the fields the skills read (name/repo/path/branch/status).
"""

from __future__ import annotations

from shared.src.taxonomy_sdc_constant import WORKTREE_STATUS_ACTIVE
from shared.src.taxonomy_sdc_error import WorktreeError
from worktree.src.contract_worktree_protocol import IWorktreeManifestProtocol
from worktree.src.taxonomy_worktree_request import (
    WorktreeRequest,
    WorktreeResult,
)
from worktree.src.utility_worktree_helper import (
    build_manifest,
    list_manifests,
    manifest_path,
    read_manifest,
    transition_status,
    write_manifest,
)

# ─── Block 1: Module Declaration ───────────────────────────────────────


class CapabilitiesWorktreeManifest(IWorktreeManifestProtocol):
    """Worktree manifest read/write capability."""

    def __init__(self) -> None:
        pass

    # ─── Block 2: Module Contract ──────────────────────────────────────

    def ls(self, request: WorktreeRequest) -> WorktreeResult:
        entries = list_manifests(request.repo or None)
        return WorktreeResult(
            payload={"worktrees": entries, "count": len(entries)},
            exit_code=0,
        )

    def write(self, request: WorktreeRequest) -> WorktreeResult:
        resolved_status = request.status or WORKTREE_STATUS_ACTIVE
        data = build_manifest(
            name=request.name,
            repo=request.repo,
            path=request.path,
            branch=request.branch,
            base_branch=request.base_branch,
            parent=request.parent,
            status=resolved_status,
        )
        write_manifest(manifest_path(request.repo, request.name), data)
        return WorktreeResult(payload=data, exit_code=0)

    def read(self, request: WorktreeRequest) -> WorktreeResult:
        return WorktreeResult(
            payload=self._read(request.repo, request.name), exit_code=0
        )

    def remove(self, request: WorktreeRequest) -> WorktreeResult:
        return WorktreeResult(
            payload=self._remove(request.repo, request.name), exit_code=0
        )

    def set_status(self, request: WorktreeRequest) -> WorktreeResult:
        return WorktreeResult(
            payload=self._set_status(request.repo, request.name, request.status),
            exit_code=0,
        )

    # ─── Block 3: Module Helpers ───────────────────────────────────────

    @staticmethod
    def _read(repo: str, name: str) -> dict:
        return read_manifest(manifest_path(repo, name))

    @staticmethod
    def _set_status(repo: str, name: str, status: str) -> dict:
        path = manifest_path(repo, name)
        data = read_manifest(path)
        updated = transition_status(data, status)
        write_manifest(path, updated)
        return updated

    @staticmethod
    def _remove(repo: str, name: str) -> dict:
        path = manifest_path(repo, name)
        data = read_manifest(path)
        try:
            path.unlink()
        except FileNotFoundError:
            pass
        except OSError as exc:
            raise WorktreeError(f"worktree: could not remove manifest {path}: {exc}")
        return data

    def __repr__(self) -> str:
        return "CapabilitiesWorktreeManifest()"
