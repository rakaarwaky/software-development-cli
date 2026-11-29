"""Git agent orchestrator (AES agent layer).

Receives a git request, routes it to the owning capability seam by its
concrete request type (watchlist, checks, or gate), and returns the
matching typed result. Pure dispatch — no I/O, no computation.
"""

from __future__ import annotations

from shared.src.common.taxonomy_sdc_error import GitUsageError
from shared.src.git.contract_git_aggregate import GitRequest, GitResult, IGitAggregate
from shared.src.git.contract_git_protocol import (
    IGitGhChecksProtocol,
    IGitGhGateProtocol,
    IGitWatchlistProtocol,
)
from shared.src.git.taxonomy_git_request import (
    GitChecksRequest,
    GitGateRequest,
    GitWatchlistRequest,
)

# ─── Block 1: Module Declaration ──────────────────────────────────────


class AgentGit(IGitAggregate):
    """Agent orchestrator for the git feature.

    Routes each request to the watchlist, checks, or gate capability seam
    by the request's concrete type.
    """

    def __init__(
        self,
        watchlist_cap: IGitWatchlistProtocol,
        checks_cap: IGitGhChecksProtocol,
        gate_cap: IGitGhGateProtocol,
    ) -> None:
        self._watchlist = watchlist_cap
        self._checks = checks_cap
        self._gate = gate_cap

    # ─── Block 2: Module Contract ──────────────────────────────────────

    def dispatch(self, request: GitRequest) -> GitResult:
        if isinstance(request, GitWatchlistRequest):
            return self._watchlist.watchlist(request)
        if isinstance(request, GitChecksRequest):
            return self._checks.checks(request)
        if isinstance(request, GitGateRequest):
            return self._gate.gate(request)
        raise GitUsageError(f"git: unknown request type {type(request).__name__!r}")

    # ─── Block 3: Module Helpers ───────────────────────────────────────

    @classmethod
    def create(
        cls,
        watchlist_cap: IGitWatchlistProtocol,
        checks_cap: IGitGhChecksProtocol,
        gate_cap: IGitGhGateProtocol,
    ) -> AgentGit:
        return cls(
            watchlist_cap=watchlist_cap,
            checks_cap=checks_cap,
            gate_cap=gate_cap,
        )

    def __repr__(self) -> str:
        return "AgentGit()"