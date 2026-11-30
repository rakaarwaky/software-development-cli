"""Host helper shared utility (AES utility layer)."""

from __future__ import annotations

import os
import re
import shutil
import stat
import subprocess
import sys
import uuid
from pathlib import Path

from shared.src.common.taxonomy_sdc_constant import (
    DEVELOP_ROOT_DIRNAME,
    DEVELOP_ROOT_SUBDIR,
    GIT_TIMEOUT_SECONDS,
    VALID_SKILL_SUBDIRS,
)
from shared.src.common.taxonomy_sdc_error import HostError
from shared.src.host.taxonomy_host_request import HostResult


def make_run_id() -> str:
    return str(uuid.uuid4().hex[:8])


_VALID_SUBDIRS = VALID_SKILL_SUBDIRS


def resolve_subdir(subdir: str) -> str:
    if subdir not in _VALID_SUBDIRS:
        raise HostError(f"host: unknown subdir {subdir!r}; expected one of {_VALID_SUBDIRS!r}")
    return subdir


def develop_root() -> Path:
    return Path.home() / DEVELOP_ROOT_DIRNAME / DEVELOP_ROOT_SUBDIR


def repo_slug() -> str:
    try:
        toplevel_result = subprocess.run(
            ["git", "rev-parse", "--show-toplevel"],
            capture_output=True, check=False, text=True, timeout=GIT_TIMEOUT_SECONDS,
        )
    except (OSError, subprocess.SubprocessError):
        raise HostError("host: git command failed")
    if toplevel_result.returncode != 0 or not toplevel_result.stdout.strip():
        raise HostError("host: not inside a git repository")
    name = Path(toplevel_result.stdout.strip()).name
    slug = re.sub(r"[^a-z0-9-]+", "-", name.lower()).strip("-")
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
    path = develop_root() / subdir / run_id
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
            print(f"host: refusing to remove path outside {root}: {raw}", file=sys.stderr)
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
    return subprocess.run(["gh", *args], capture_output=True, text=True, timeout=30)


def load_watchlist(path: Path) -> dict:
    if path.exists():
        import json
        return json.loads(path.read_text())
    return {}


def save_watchlist(path: Path, data: dict) -> None:
    import json
    path.write_text(json.dumps(data, indent=2))