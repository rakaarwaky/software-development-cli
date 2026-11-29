"""Git helper shared utility (AES utility layer).

Stateless mechanics for the repo/GitHub-awareness feature: the ``gh``
subprocess runner, an ANSI-escape stripper for colorized ``gh --json``
output, and a trailing-comma-tolerant ``repo.json`` load/save pair.
"""

from __future__ import annotations

import json
import re
import subprocess  # nosec: trusted system gh calls
from pathlib import Path

from shared.src.common.taxonomy_sdc_constant import (
    DEVELOP_ROOT_DIRNAME,
    DEVELOP_ROOT_SUBDIR,
)
from shared.src.common.taxonomy_sdc_error import GitError

#: Timeout (seconds) for one ``gh`` invocation.
GH_TIMEOUT_SECONDS = 30

#: ``gh`` colorizes its own ``--json`` output even when stdout is not a
#: TTY and ignores ``NO_COLOR``/``GH_NO_COLOR`` for the JSON payload, so
#: the escape sequences must be stripped before parsing.
_ANSI_ESCAPE = re.compile(r"\x1b\[[0-9;]*m")

#: A comma immediately followed (after optional whitespace) by a closing
#: bracket/brace — the trailing comma the live ``repo.json`` carries.
_TRAILING_COMMA = re.compile(r",(\s*[\]}])")


def develop_root() -> Path:
    """Return ``~/.agents/develop`` (the watchlist's parent dir)."""
    return Path.home() / DEVELOP_ROOT_DIRNAME / DEVELOP_ROOT_SUBDIR


def watchlist_path() -> Path:
    """Return the canonical ``~/develop/repo.json`` path."""
    return develop_root() / "repo.json"


def strip_ansi(text: str) -> str:
    """Strip ANSI color escape codes from ``gh`` output."""
    return _ANSI_ESCAPE.sub("", text)


def gh_run(args: list[str]) -> subprocess.CompletedProcess:
    """Run ``gh <args>`` and capture its output.

    Raises ``GitError`` when the ``gh`` executable is missing or the
    invocation times out.
    """
    try:
        return subprocess.run(  # nosec: gh args are internally built
            ["gh", *args],
            capture_output=True,
            text=True,
            check=False,
            timeout=GH_TIMEOUT_SECONDS,
        )
    except FileNotFoundError:
        raise GitError("git: gh CLI not found on PATH")
    except subprocess.TimeoutExpired:
        raise GitError(f"git: gh {' '.join(args)} timed out")


def load_watchlist(path: Path) -> dict:
    """Load ``repo.json`` with a trailing-comma fallback.

    The live ``~/develop/repo.json`` carries trailing commas, which strict
    JSON rejects. A strict parse is tried first; on failure the
    ``,<close>`` pairs are stripped and the parse retried. If that still
    fails, ``GitError`` carries the verbatim error.
    """
    raw = path.read_text()
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        cleaned = _TRAILING_COMMA.sub(r"\1", raw)
        try:
            return json.loads(cleaned)
        except json.JSONDecodeError as exc:
            raise GitError(f"git: {path} is not valid JSON: {exc}")


def save_watchlist(path: Path, data: dict) -> None:
    """Write ``repo.json`` atomically (temp file + rename)."""
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2) + "\n")
    tmp.rename(path)