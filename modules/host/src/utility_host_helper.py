"""Host helper shared utility (AES utility layer)."""

from __future__ import annotations

import os
import shutil
import stat
import sys
import uuid
from pathlib import Path

from host.src.taxonomy_host_request import HostResult
from shared.src.taxonomy_sdc_constant import (
    DEVELOP_ROOT,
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
    from shared.src.taxonomy_sdc_constant import _SLUG_DASH_RE, _SLUG_INVALID_RE

    slug = _SLUG_INVALID_RE.sub("-", name.lower()).strip("-")
    return _SLUG_DASH_RE.sub("-", slug)


def resolve_subdir(subdir: str) -> str:
    if subdir not in _VALID_SUBDIRS:
        raise HostError(
            f"host: unknown subdir {subdir!r}; expected one of {_VALID_SUBDIRS!r}"
        )
    return subdir


def develop_root() -> Path:
    return Path.home() / DEVELOP_ROOT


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


def make_scratch_dir(subdir: str, run_id: str, slug: str) -> Path:
    path = develop_root() / slug / subdir / run_id
    path.mkdir(parents=True, exist_ok=True)
    try:
        path.chmod(stat.S_IRWXU)
    except OSError:
        pass
    return path


def make_setup_result(subdir: str, slug: str) -> HostResult:
    run_id = make_run_id()
    scratch = make_scratch_dir(subdir, run_id, slug)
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
