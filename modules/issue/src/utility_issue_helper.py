"""Issue-worker shared utility (AES utility layer).

Stateless helpers for the issue-worker pipeline, folded from the
standalone ``common.py``: the ``gh`` CLI runner with its classified
failures, the artifact directory resolver, and the ``repo.json``
watchlist lookup. Stdlib only.
"""

from __future__ import annotations

import json
import subprocess  # nosec: gh args are internally built
import uuid
from pathlib import Path

from issue.src.taxonomy_issue_request import IssueContext
from shared.src.taxonomy_sdc_constant import (
    DEVELOP_ROOT,
)
from shared.src.taxonomy_sdc_error import GhAuthError, GhRateLimited

#: gh CLI invocations never block a run longer than this.
GH_TIMEOUT = 30

#: The watchlist registry of bot-processed repos.
WATCHLIST_PATH = Path.home() / DEVELOP_ROOT / "repo.json"

# gh reports HTTP status codes only via stderr text (it exits 1 for every
# API error), so the failure class is matched against the stderr.
_RATE_LIMIT_MARKERS = ("rate limit", "http 403", "http 429", "secondary rate limit")
_AUTH_MARKERS = ("http 401", "authentication failed", "token is invalid", "auth")


def repo_name_from_watchlist(repo_root: Path) -> str | None:
    """Look up the repo's GitHub name in repo.json by matching its local path.

    Returns the lower-cased repo name, or None when the path is not in the
    watchlist. The watchlist lives at ``$HOME/develop/repo.json``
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


def _repo_name_from_git_remote(repo_root: Path) -> str | None:
    """Extract the lower-cased GitHub repo name from ``git -C <root> remote get-url origin``."""
    try:
        res = subprocess.run(  # nosec: git args are internally built
            ["git", "-C", str(repo_root), "remote", "get-url", "origin"],
            capture_output=True,
            text=True,
            check=False,
            timeout=10,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if res.returncode != 0 or not res.stdout.strip():
        return None
    url = res.stdout.strip().rstrip("/")
    while url.endswith(".git"):
        url = url[:-4]
    if ":" in url and "//" not in url:
        url = url.rsplit(":", 1)[-1]
    name = url.rsplit("/", 1)[-1]
    return name.lower() if name else None


def issue_worker_base(repo_root: str | Path) -> Path:
    """Return ~/develop/<repo_name>/issue-worker/, creating it if needed.

    ``repo_name`` is the GitHub repository name, not the local folder name.
    For repos checked out under a differently-named directory (submodules,
    nested worktrees, renamed clones) the folder name would be wrong;
    resolution checks the watchlist first, then ``git remote get-url origin``,
    and falls back to the resolved folder name only when neither is available.
    """
    root = Path(repo_root).resolve()
    repo_name = (
        repo_name_from_watchlist(root)
        or _repo_name_from_git_remote(root)
        or root.name.lower()
    )
    base = Path.home() / DEVELOP_ROOT / repo_name / "issue-worker"
    base.mkdir(parents=True, exist_ok=True)
    return base


#: Artifact file names, one per pipeline step.
SCAN_OUT_NAME = "task-tracker-scan.json"
DISCOVERY_NAME = "task-tracker-discovery.json"


def _auto_discover(root: Path) -> dict[str, object]:
    """Auto-generate a discovery JSON from the repo's modules/ structure.

    Scans ``modules/*/`` for ``FRD.md`` and ``BACKLOG.md`` files, and
    picks up root-level ``PRD.md`` / ``ROADMAP.md``. Returns the
    discovery dict (``{"root": [...], "features": [...]}``). When no
    modules dir or spec docs exist, returns an empty discovery so the
    pipeline still proceeds.
    """
    root_docs: list[str] = []
    for name in ("PRD.md", "ROADMAP.md"):
        if (root / name).is_file():
            root_docs.append(name)

    features: list[dict[str, object]] = []
    modules_dir = root / "modules"
    if modules_dir.is_dir():
        for entry in sorted(modules_dir.iterdir()):
            if not entry.is_dir() or entry.name.startswith("__"):
                continue
            docs: list[str] = []
            for spec in ("FRD.md", "BACKLOG.md"):
                if (entry / spec).is_file():
                    docs.append(f"modules/{entry.name}/{spec}")
            if docs:
                features.append({
                    "name": entry.name,
                    "dir": f"modules/{entry.name}",
                    "docs": docs,
                })

    return {"root": root_docs, "features": features}


def ensure_discovery(root: Path, artifact_dir: Path) -> Path:
    """Return a valid discovery JSON path for ``root``, auto-generating one if none exists.

    Checks in order:
    1. ``root / "docs" / "feature_schema.json"`` (canonical location)
    2. ``root / "discovery.json"`` (repo-root fallback)
    3. ``artifact_dir / DISCOVERY_NAME`` (a prior run's cached copy)
    4. Auto-generated from ``modules/`` structure (writes into artifact_dir)
    """
    canonical = root / "docs" / "feature_schema.json"
    if canonical.is_file():
        return canonical
    repo_fallback = root / "discovery.json"
    if repo_fallback.is_file():
        return repo_fallback
    cached = artifact_dir / DISCOVERY_NAME
    if cached.is_file():
        return cached
    discovery = _auto_discover(root)
    cached.write_text(json.dumps(discovery, indent=2) + "\n", encoding="utf-8")
    return cached


def _make_run_id() -> str:
    """Generate an 8-hex-char run id (inlined from host utility to avoid cross-utility import)."""
    return uuid.uuid4().hex[:8]


def resolve_issue_context(repo_root: str | Path) -> IssueContext:
    """Resolve every artifact path for ``repo_root`` under a fresh run dir.

    ``discovery`` defaults to the repo's ``docs/feature_schema.json`` and
    falls back to the run's own discovery artifact when the canonical
    file is missing (the same detection the run step used to inline).
    """
    root = Path(repo_root).resolve() if repo_root else Path.cwd()
    run_id = _make_run_id()
    artifact_dir = issue_worker_base(root) / run_id
    artifact_dir.mkdir(parents=True, exist_ok=True)
    discovery = ensure_discovery(root, artifact_dir)
    return IssueContext(
        repo_root=root,
        run_id=run_id,
        artifact_dir=artifact_dir,
        discovery=discovery,
        scan_out=artifact_dir / SCAN_OUT_NAME,
    )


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
    if proc.returncode == 429 or any(
        marker in lowered for marker in _RATE_LIMIT_MARKERS
    ):
        raise GhRateLimited(f"gh {' '.join(args)}: {stderr}")
    if any(marker in lowered for marker in _AUTH_MARKERS):
        raise GhAuthError(f"gh {' '.join(args)}: {stderr}")
    raise RuntimeError(f"gh {' '.join(args)} exited {proc.returncode}: {stderr}")
