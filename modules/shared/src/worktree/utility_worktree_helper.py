"""Worktree helper shared utility (AES utility layer).

Stateless helpers shared across the worktree capabilities and agent:
manifest path resolution, JSON read/write, git worktree subprocess
wrappers, and status transitions. No class definitions, no state — pure
module-level functions only (AES404).
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess  # nosec: trusted system git calls
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from shared.src.common.taxonomy_sdc_constant import (
    GIT_TIMEOUT_SECONDS,
    VALID_WORKTREE_STATUSES,
    WORKTREE_MANIFEST_SUBDIR,
    WORKTREE_ROOT_DIRNAME,
    WORKTREE_STATUS_ACTIVE,
)
from shared.src.common.taxonomy_sdc_error import WorktreeError, WorktreeSpecError

#: Python 3.9-compatible alias for the UTC tzinfo object.
UTC = timezone.utc

#: Slug pattern: lowercase alphanumerics plus dashes.
_SLUG_INVALID_RE = re.compile(r"[^a-z0-9-]+")
_SLUG_DASH_RE = re.compile(r"-{2,}")


def _git_executable() -> str:
    """Return the absolute path to the git executable, or ``git`` as fallback."""
    found = shutil.which("git")
    return found if found is not None else "git"


def slugify(name: str) -> str:
    """Slugify ``name`` to lowercase-alphanumeric-plus-dash."""
    slug = _SLUG_INVALID_RE.sub("-", name.lower()).strip("-")
    return _SLUG_DASH_RE.sub("-", slug)


def worktree_root() -> Path:
    """Return ``~/develop`` — the worktree catalog root."""
    return Path.home() / WORKTREE_ROOT_DIRNAME


def manifest_dir(repo: str) -> Path:
    """Return ``~/develop/worktrees/<repo>/worktrees`` for the given repo slug."""
    return worktree_root() / WORKTREE_MANIFEST_SUBDIR / repo / WORKTREE_MANIFEST_SUBDIR


def manifest_path(repo: str, name: str) -> Path:
    """Return ``~/develop/worktrees/<repo>/worktrees/<name>.json``."""
    return manifest_dir(repo) / f"{name}.json"


def now_utc_iso() -> str:
    """Return the current UTC time as an ISO-8601 string (seconds precision)."""
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _run_git(args: list[str], cwd: str | None = None) -> subprocess.CompletedProcess:
    """Run a git command, capturing output. Raises WorktreeError on failure."""
    try:
        return subprocess.run(  # nosec: git args are internally built
            [_git_executable(), *args],
            capture_output=True,
            text=True,
            check=False,
            cwd=cwd,
            timeout=GIT_TIMEOUT_SECONDS,
        )
    except FileNotFoundError:
        raise WorktreeError("worktree: git executable not found on PATH")
    except subprocess.TimeoutExpired:
        raise WorktreeError("worktree: git command timed out")
    except OSError as exc:
        raise WorktreeError(f"worktree: git command failed: {exc}")


def git_toplevel() -> str:
    """Return the absolute toplevel of the current git working tree.

    Raises WorktreeError when the current directory is not inside a git
    repository.
    """
    result = _run_git(["rev-parse", "--show-toplevel"])
    if result.returncode != 0 or not result.stdout.strip():
        raise WorktreeError("worktree: not inside a git repository")
    return result.stdout.strip()


def git_common_dir() -> str:
    """Return the absolute git common dir of the current working tree."""
    result = _run_git(["rev-parse", "--git-common-dir"])
    if result.returncode != 0 or not result.stdout.strip():
        raise WorktreeError("worktree: not inside a git repository")
    return result.stdout.strip()


def current_branch() -> str:
    """Return the current branch name (empty string when detached)."""
    result = _run_git(["rev-parse", "--abbrev-ref", "HEAD"])
    if result.returncode != 0:
        return ""
    return result.stdout.strip()


def repo_slug_from_path(path: str) -> str:
    """Derive a repo slug from a git toplevel path's directory name."""
    slug = slugify(Path(path).name)
    if not slug:
        raise WorktreeError(f"worktree: could not derive repo slug from {path!r}")
    return slug


def git_worktree_add(
    path: str,
    branch: str = "",
    base_branch: str = "",
    force: bool = False,
) -> None:
    """Run ``git worktree add`` for *path*.

    When *branch* is given, a new branch is created at *base_branch*
    (``-b <branch> <base_branch>``). Otherwise the worktree checks out
    *base_branch* (or the current HEAD when empty). Raises WorktreeError
    on a non-zero git exit.
    """
    args = ["worktree", "add"]
    if force:
        args.append("--force")
    if branch:
        args += ["-b", branch, path]
        if base_branch:
            args.append(base_branch)
    else:
        args.append(path)
        if base_branch:
            args.append(base_branch)
    result = _run_git(args)
    if result.returncode != 0:
        detail = (result.stderr or result.stdout).strip()
        raise WorktreeError(f"worktree: git worktree add failed: {detail}")


def git_worktree_remove(path: str, force: bool = False) -> None:
    """Run ``git worktree remove`` for *path*. Raises WorktreeError on failure."""
    args = ["worktree", "remove"]
    if force:
        args.append("--force")
    args.append(path)
    result = _run_git(args)
    if result.returncode != 0:
        detail = (result.stderr or result.stdout).strip()
        raise WorktreeError(f"worktree: git worktree remove failed: {detail}")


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
            current = {"worktree": line[len("worktree "):].strip()}
        elif line.startswith("branch "):
            current["branch"] = line[len("branch "):].strip()
        elif line.startswith("HEAD "):
            current["head"] = line[len("HEAD "):].strip()
        elif line == "bare":
            current["bare"] = "true"
        elif line == "detached":
            current["detached"] = "true"
    if current:
        entries.append(current)
    return entries


def git_worktree_list() -> list[dict[str, str]]:
    """Return the parsed ``git worktree list --porcelain`` entries."""
    result = _run_git(["worktree", "list", "--porcelain"])
    if result.returncode != 0:
        detail = (result.stderr or result.stdout).strip()
        raise WorktreeError(f"worktree: git worktree list failed: {detail}")
    return parse_porcelain(result.stdout)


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

    root = worktree_root() / WORKTREE_MANIFEST_SUBDIR
    if not root.is_dir():
        return []
    repos = [repo] if repo else sorted(
        p.name for p in root.iterdir() if p.is_dir()
    )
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