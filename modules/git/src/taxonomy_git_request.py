"""Git-domain request/response VOs (AES taxonomy layer).

Pure-data VOs for the repo/GitHub-awareness contract. The CLI surface
builds a request from argv; the capability returns a typed result.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class GitWatchlistRequest:
    """Request dispatched to the watchlist capability.

    ``action`` is one of ``list``, ``add``, or ``remove``.
    ``name`` identifies a repo entry; ``path``, ``url``, ``branch``,
    ``ci_yaml``, ``mergify_yaml``, and ``release_yaml`` are read on
    ``add``.
    """

    action: str = "list"
    name: str = ""
    path: str = ""
    url: str = ""
    branch: str = ""
    ci_yaml: str = ""
    mergify_yaml: str = ""
    release_yaml: str = ""


@dataclass(frozen=True)
class GitWatchlistResult:
    """Result returned by the watchlist capability.

    ``entries`` carries the full ``repos`` array on ``list``; ``entry``
    carries the single matched/added entry on ``get``/``add``; ``removed``
    is ``True`` on a successful ``remove``.
    """

    action: str = ""
    entries: list = field(default_factory=list)
    entry: dict = field(default_factory=dict)
    removed: bool = False


@dataclass(frozen=True)
class GitChecksRequest:
    """Request dispatched to the GitHub checks capability.

    ``pr`` is the pull-request number; ``repo`` is an optional
    ``owner/repo`` pin (empty falls back to the gh default repo).
    """

    pr: int = 0
    repo: str = ""


@dataclass(frozen=True)
class GitChecksResult:
    """Result returned by the GitHub checks capability.

    ``state`` is ``green``, ``red``, or ``pending``. ``green`` is the
    boolean verdict; ``rollup`` is the raw ``statusCheckRollup`` list;
    ``per_check`` holds the failing + pending entries.
    """

    state: str = ""
    green: bool = False
    rollup: list = field(default_factory=list)
    per_check: list = field(default_factory=list)


@dataclass(frozen=True)
class GitGateRequest:
    """Request dispatched to the author gate capability.

    ``pr`` is the pull-request number; ``repo`` is an optional
    ``owner/repo`` pin; ``draft`` restricts the gate to draft PRs;
    ``author`` overrides the expected author login.
    """

    pr: int = 0
    repo: str = ""
    draft: bool = False
    author: str = ""


@dataclass(frozen=True)
class GitGateResult:
    """Result returned by the author gate capability.

    ``ok`` is the verdict; ``author`` is the resolved PR author login;
    ``reason`` explains a refusal (empty when ``ok``).
    """

    ok: bool = False
    author: str = ""
    reason: str = ""
