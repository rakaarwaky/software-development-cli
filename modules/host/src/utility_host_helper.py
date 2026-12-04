"""Host helper shared utility (AES utility layer)."""

from __future__ import annotations

import json
import os
import re
import shutil
import stat
import subprocess
import sys
import uuid
from pathlib import Path

from host.src.taxonomy_host_request import HostResult
from shared.src.taxonomy_sdc_constant import (
    DEVELOP_ROOT,
    GIT_TIMEOUT_SECONDS,
    VALID_SKILL_SUBDIRS,
)
from shared.src.taxonomy_sdc_error import HostError


def make_run_id() -> str:
    return str(uuid.uuid4().hex[:8])


_VALID_SUBDIRS = VALID_SKILL_SUBDIRS


def _slugify(name: str) -> str:
    """Slugify ``name`` to lowercase-alphanumeric-plus-dash.

    Mirrors ``shared.src.utility_sdc_common.slugify``: replaces runs of
    non-slug characters with a single dash, then strips leading/trailing
    dashes. The two copies must stay byte-identical — the cross-module
    consistency test ``unit_utility_consistency`` enforces that.
    """
    slug = re.sub(r"[^a-z0-9-]+", "-", name.lower()).strip("-")
    return re.sub(r"-{2,}", "-", slug)


def resolve_subdir(subdir: str) -> str:
    if subdir not in _VALID_SUBDIRS:
        raise HostError(
            f"host: unknown subdir {subdir!r}; expected one of {_VALID_SUBDIRS!r}"
        )
    return subdir


def develop_root() -> Path:
    return Path.home() / DEVELOP_ROOT


def repo_slug() -> str:
    """Return the git repository slug (from remote origin, else git toplevel dir name).

    Resolution order:
    1. ``git remote get-url origin`` — extract the repo name and slugify.
    2. ``git rev-parse --show-toplevel`` dir name — slugify as fallback.

    Raises ``HostError`` when the current directory is not inside a git
    repository or the slug cannot be derived.
    """
    try:
        toplevel_result = subprocess.run(
            ["git", "rev-parse", "--show-toplevel"],
            capture_output=True,
            check=False,
            text=True,
            timeout=GIT_TIMEOUT_SECONDS,
        )
    except (OSError, subprocess.SubprocessError):
        raise HostError("host: git command failed")
    if toplevel_result.returncode != 0 or not toplevel_result.stdout.strip():
        raise HostError("host: not inside a git repository")

    remote_result = subprocess.run(
        ["git", "remote", "get-url", "origin"],
        capture_output=True,
        check=False,
        text=True,
        timeout=GIT_TIMEOUT_SECONDS,
    )
    if remote_result.returncode == 0 and remote_result.stdout.strip():
        url = remote_result.stdout.strip().rstrip("/")
        while url.endswith(".git"):
            url = url[:-4]
        if ":" in url and "//" not in url:
            url = url.rsplit(":", 1)[-1]
        name = url.rsplit("/", 1)[-1]
        if name:
            slug = _slugify(name)
            if slug:
                return slug

    name = Path(toplevel_result.stdout.strip()).name
    slug = _slugify(name)
    if not slug:
        raise HostError("host: could not derive project repo name from git root")
    return slug


def resolve_python() -> str:
    if os.name != "posix" or sys.platform != "linux":
        raise HostError("host: this helper runs on Linux only")
    current = sys.executable or ""
    if current and sys.version_info.major == 3:
        return current
    found = shutil.which("python3")
    if found:
        return found
    raise HostError("host: no Python 3 interpreter found")


def make_scratch_dir(subdir: str, run_id: str) -> Path:
    slug = repo_slug()
    path = develop_root() / slug / subdir / run_id
    path.mkdir(parents=True, exist_ok=True)
    try:
        path.chmod(stat.S_IRWXU)
    except OSError:
        pass
    return path


def make_setup_result(subdir: str) -> HostResult:
    repo_slug()
    run_id = make_run_id()
    scratch = make_scratch_dir(subdir, run_id)
    return HostResult(
        python=resolve_python(),
        scratch_dir=str(scratch),
        run_id=run_id,
    )


def make_cleanup_result(paths: list[str]) -> HostResult:
    failed = 0
    root = develop_root().resolve()
    for raw in paths:
        try:
            path = Path(raw).expanduser().resolve()
            path.relative_to(root)
        except ValueError:
            print(
                f"host: refusing to remove path outside {root}: {raw}", file=sys.stderr
            )
            failed += 1
            continue
        except OSError as exc:
            print(f"host: could not resolve {raw}: {exc}", file=sys.stderr)
            failed += 1
            continue
        try:
            if path.is_dir():
                shutil.rmtree(path)
            else:
                path.unlink()
        except FileNotFoundError:
            pass
        except OSError as exc:
            print(f"host: could not remove {raw}: {exc}", file=sys.stderr)
            failed += 1
    return HostResult(failed_count=failed)


def strip_ansi(text: str) -> str:
    return re.sub(r"\x1b\[[0-9;]*m", "", text)


def gh_run(args: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["gh", *args], capture_output=True, check=False, text=True, timeout=30
    )


def load_watchlist(path: Path) -> dict:
    if path.exists():
        return json.loads(path.read_text())
    return {}


def save_watchlist(path: Path, data: dict) -> None:
    path.write_text(json.dumps(data, indent=2))
