"""Watchlist-domain request/response VOs (AES taxonomy layer).

Pure-data VOs for the watchlist contract. The CLI surface builds a
request from argv; the capability returns a typed result.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class WatchlistRequest:
    """Request dispatched to a watchlist capability.

    ``action`` is one of ``list``, ``add``, or ``remove``.
    ``name`` identifies a repo entry; ``path``, ``url``, ``branch``,
    ``ci_yaml``, ``mergify_yaml``, and ``release_yaml`` are read on
    ``add``. ``repo`` is an optional name filter read on ``list``:
    when set, only the matching entry is returned; when empty, all
    entries are returned.
    """

    action: str = "list"
    name: str = ""
    path: str = ""
    url: str = ""
    branch: str = ""
    ci_yaml: str = ""
    mergify_yaml: str = ""
    release_yaml: str = ""
    repo: str = ""


@dataclass(frozen=True)
class WatchlistResult:
    """Result returned by a watchlist capability.

    ``entries`` carries the full ``repos`` array on ``list``; ``entry``
    carries the single matched/added entry on ``add``; ``removed`` is
    ``True`` on a successful ``remove``.
    """

    action: str = ""
    entries: list = field(default_factory=list)
    entry: dict = field(default_factory=dict)
    removed: bool = False
