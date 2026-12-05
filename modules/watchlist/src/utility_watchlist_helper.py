"""Watchlist shared utility (AES utility layer).

Stateless mechanics for the repo watchlist feature: a
trailing-comma-tolerant ``repo.json`` load/save pair.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from shared.src.taxonomy_sdc_constant import (
    DEVELOP_ROOT,
)
from shared.src.taxonomy_sdc_error import WatchlistError

#: A comma immediately followed (after optional whitespace) by a closing
#: bracket/brace — the trailing comma the live ``repo.json`` carries.
_TRAILING_COMMA = re.compile(r",(\s*[\]}])")


def develop_root() -> Path:
    """Return ``~/develop`` (the watchlist's parent dir)."""
    return Path.home() / DEVELOP_ROOT


def watchlist_path() -> Path:
    """Return the canonical ``~/develop/repo.json`` path."""
    return develop_root() / "repo.json"


def load_watchlist(path: Path) -> dict:
    """Load ``repo.json`` with a trailing-comma fallback.

    The live ``~/develop/repo.json`` carries trailing commas, which strict
    JSON rejects. A strict parse is tried first; on failure the
    ``,<close>`` pairs are stripped and the parse retried. If that still
    fails, ``WatchlistError`` carries the verbatim error.
    """
    raw = path.read_text()
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        cleaned = _TRAILING_COMMA.sub(r"\1", raw)
        try:
            return json.loads(cleaned)
        except json.JSONDecodeError as exc:
            raise WatchlistError(f"watchlist: {path} is not valid JSON: {exc}")


def save_watchlist(path: Path, data: dict) -> None:
    """Write ``repo.json`` atomically (temp file + rename)."""
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2) + "\n")
    tmp.rename(path)
