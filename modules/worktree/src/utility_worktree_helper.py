"""Worktree helper shared utility (AES utility layer).

Stateless helpers shared across the worktree capabilities and agent:
manifest path resolution, JSON read/write, git worktree subprocess
wrappers, and status transitions. No class definitions, no state — pure
module-level functions only (AES404).
"""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from shared.src.taxonomy_sdc_constant import (
    VALID_WORKTREE_STATUSES,
    WORKTREE_MANIFEST_SUBDIR,
    WORKTREE_ROOT_DIRNAME,
    WORKTREE_STATUS_ACTIVE,
)
from shared.src.taxonomy_sdc_error import WorktreeError, WorktreeSpecError

#: Python 3.9-compatible alias for the UTC tzinfo object.
UTC = timezone.utc


def worktree_root() -> Path:
    """Return ``~/develop`` — the worktree catalog root."""
    return Path.home() / WORKTREE_ROOT_DIRNAME


def manifest_dir(repo: str) -> Path:
    """Return ``~/develop/<repo>/worktrees`` for the given repo slug."""
    return worktree_root() / repo / WORKTREE_MANIFEST_SUBDIR


def manifest_path(repo: str, name: str) -> Path:
    """Return ``~/develop/<repo>/worktrees/<name>.json``."""
    return manifest_dir(repo) / f"{name}.json"


def now_utc_iso() -> str:
    """Return the current UTC time as an ISO-8601 string (seconds precision)."""
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_porcelain(text: str) -> list[dict[str, str]]:
    """Parse ``git worktree list --porcelain`` output into a list of dicts.

    Each worktree block becomes ``{"worktree", "branch", "bare", "detached",
    "head"}`` with missing keys omitted. Blocks are separated by blank lines.
    """
    entries: list[dict[str, str]] = []
    current: dict[str, str] = {}
    for raw in text.splitlines():
        line = raw.rstrip()
        if not line:
            if current:
                entries.append(current)
                current = {}
            continue
        if line.startswith("worktree "):
            if current:
                entries.append(current)
            current = {"worktree": line[len("worktree ") :].strip()}
        elif line.startswith("branch "):
            current["branch"] = line[len("branch ") :].strip()
        elif line.startswith("HEAD "):
            current["head"] = line[len("HEAD ") :].strip()
        elif line == "bare":
            current["bare"] = "true"
        elif line == "detached":
            current["detached"] = "true"
    if current:
        entries.append(current)
    return entries


def read_manifest(path: Path) -> dict[str, Any]:
    """Read and validate a manifest JSON file.

    Raises WorktreeSpecError when the file is missing, unreadable, not a
    JSON object, or fails required-field validation.
    """
    try:
        raw = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        raise WorktreeSpecError(f"worktree: manifest not found: {path}")
    except OSError as exc:
        raise WorktreeSpecError(f"worktree: could not read manifest {path}: {exc}")
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise WorktreeSpecError(f"worktree: invalid JSON in manifest {path}: {exc}")
    if not isinstance(data, dict):
        raise WorktreeSpecError(f"worktree: manifest {path} must be a JSON object")
    _validate_manifest(data, path)
    return data


def write_manifest(path: Path, data: dict[str, Any]) -> None:
    """Write *data* as JSON to *path* atomically (mode 0o600).

    Raises WorktreeError wrapping any OSError from the filesystem.
    """
    _validate_manifest(data, path)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(path.suffix + ".tmp")
        tmp.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
        try:
            os.chmod(tmp, 0o600)
        except OSError:
            pass
        os.replace(tmp, path)
    except OSError as exc:
        raise WorktreeError(f"worktree: could not write manifest {path}: {exc}")


def _validate_manifest(data: dict[str, Any], path: Path) -> None:
    """Validate the required manifest fields and status value."""
    for field in ("name", "repo", "path", "branch"):
        value = data.get(field)
        if not isinstance(value, str) or not value:
            raise WorktreeSpecError(
                f"worktree: manifest {path} missing required field {field!r}"
            )
    status = data.get("status")
    if status not in VALID_WORKTREE_STATUSES:
        raise WorktreeSpecError(
            f"worktree: manifest {path} has invalid status {status!r}; "
            f"expected one of {list(VALID_WORKTREE_STATUSES)!r}"
        )


def build_manifest(
    name: str,
    repo: str,
    path: str,
    branch: str,
    base_branch: str = "",
    parent: str = "",
    status: str = WORKTREE_STATUS_ACTIVE,
) -> dict[str, Any]:
    """Build a manifest dict with a fresh ``created_at`` timestamp."""
    return {
        "name": name,
        "repo": repo,
        "path": path,
        "branch": branch,
        "base_branch": base_branch,
        "parent": parent,
        "status": status,
        "created_at": now_utc_iso(),
    }


def transition_status(data: dict[str, Any], status: str) -> dict[str, Any]:
    """Return a copy of *data* with ``status`` set to *status*.

    Raises WorktreeSpecError when *status* is not a valid status value.
    """
    if status not in VALID_WORKTREE_STATUSES:
        raise WorktreeSpecError(
            f"worktree: invalid status {status!r}; "
            f"expected one of {list(VALID_WORKTREE_STATUSES)!r}"
        )
    updated = dict(data)
    updated["status"] = status
    return updated


def list_manifests(repo: str | None = None) -> list[dict[str, Any]]:
    """Return every manifest under the catalog, optionally filtered by repo.

    A manifest that fails validation is skipped (logged to stderr) rather
    than aborting the listing.
    """
    import sys

    root = worktree_root()
    if not root.is_dir():
        return []
    if repo:
        repos = [repo]
    else:
        repos = [
            p.name
            for p in sorted(root.iterdir())
            if p.is_dir() and (p / WORKTREE_MANIFEST_SUBDIR).is_dir()
        ]
    out: list[dict[str, Any]] = []
    for r in repos:
        mdir = manifest_dir(r)
        if not mdir.is_dir():
            continue
        for f in sorted(mdir.glob("*.json")):
            try:
                out.append(read_manifest(f))
            except WorktreeSpecError as exc:
                print(f"worktree: skipping {f}: {exc}", file=sys.stderr)
    return out
