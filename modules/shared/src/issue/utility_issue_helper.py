"""Issue-worker shared utility (AES utility layer).

Stateless helpers for the issue-worker pipeline, folded from the
standalone ``common.py``: the ``gh`` CLI runner with its classified
failures, the artifact directory resolver, and the ``repo.json``
watchlist lookup. Stdlib only.
"""

from __future__ import annotations

import json
import subprocess  # nosec: gh args are internally built
from pathlib import Path

from shared.src.common.taxonomy_sdc_constant import (
    DEVELOP_ROOT_DIRNAME,
    DEVELOP_ROOT_SUBDIR,
)
from shared.src.common.taxonomy_sdc_error import GhAuthError, GhRateLimited

#: gh CLI invocations never block a run longer than this.
GH_TIMEOUT = 30

#: The watchlist registry of bot-processed repos.
WATCHLIST_PATH = Path.home() / DEVELOP_ROOT_DIRNAME / DEVELOP_ROOT_SUBDIR / "repo.json"

# gh reports HTTP status codes only via stderr text (it exits 1 for every
# API error), so the failure class is matched against the stderr.
_RATE_LIMIT_MARKERS = ("rate limit", "http 403", "http 429", "secondary rate limit")
_AUTH_MARKERS = ("http 401", "authentication failed", "token is invalid", "auth")


def repo_name_from_watchlist(repo_root: Path) -> str | None:
    """Look up the repo's GitHub name in repo.json by matching its local path.

    Returns the lower-cased repo name, or None when the path is not in the
    watchlist. The watchlist lives at ``$HOME/.agents/develop/repo.json``
    (the owner's shared registry of bot-processed repos).
    """
    watchlist = WATCHLIST_PATH
    if not watchlist.is_file():
        return None
    try:
        data = json.loads(watchlist.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return None
    resolved = str(repo_root.resolve())
    for entry in data.get("repos", []):
        local = str(Path(entry.get("path", "")))
        # Match on resolved absolute paths; fall back to a trailing-suffix
        # match so that a worktree checkout of the same repo still resolves.
        if Path(local).resolve() == repo_root.resolve() or resolved.endswith(
            Path(local).name
        ):
            name = entry.get("name", "")
            if name:
                return name.lower()
    return None


def artifact_dir(repo_root: str | Path) -> Path:
    """Return ~/.agents/develop/<namarepo>/issue-worker/, creating it if needed.

    ``namarepo`` is the GitHub repository name, not the local folder name.
    For repos checked out under a differently-named directory (submodules,
    nested worktrees, renamed clones) the folder name would be wrong; the
    watchlist is the authoritative source. When the repo is not in the
    watchlist the resolved folder name is used as a fallback.
    """
    root = Path(repo_root).resolve()
    repo_name = repo_name_from_watchlist(root) or root.name.lower()
    base = Path.home() / DEVELOP_ROOT_DIRNAME / DEVELOP_ROOT_SUBDIR / repo_name / "issue-worker"
    base.mkdir(parents=True, exist_ok=True)
    return base


def gh(*args: str, timeout: int = GH_TIMEOUT) -> str:
    """Run the gh CLI; return trimmed stdout on success.

    Propagates gh's stderr into the raised exception. Raise GhRateLimited
    on 403/429, GhAuthError on 401, and RuntimeError for any other
    non-zero exit.

    gh reports HTTP status codes only via stderr text (the exit code is 1
    for every API error), so the failure class is matched against the
    stderr: any 403 response is treated as rate-limited per the design
    (retryable), and 401 / auth-setup failures are permanent.
    """
    proc = subprocess.run(  # nosec: gh args are internally built
        ["gh", *args],
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
    )
    if proc.returncode == 0:
        return proc.stdout.strip()
    stderr = proc.stderr.strip()
    lowered = stderr.lower()
    if proc.returncode == 429 or any(marker in lowered for marker in _RATE_LIMIT_MARKERS):
        raise GhRateLimited(f"gh {' '.join(args)}: {stderr}")
    if any(marker in lowered for marker in _AUTH_MARKERS):
        raise GhAuthError(f"gh {' '.join(args)}: {stderr}")
    raise RuntimeError(f"gh {' '.join(args)} exited {proc.returncode}: {stderr}")