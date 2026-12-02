"""Host agent orchestrator (AES agent layer).

Routes host requests to the correct capability: setup, cleanup.
"""

from __future__ import annotations

from host.src.contract_host_aggregate import IHostAggregate
from host.src.contract_host_protocol import (
    IHostCleanupProtocol,
    IHostSetupProtocol,
)
from host.src.taxonomy_host_request import HostAction, HostRequest, HostResult
from shared.src.taxonomy_sdc_error import HostError

_SETUP_ACTION = HostAction("setup")
_CLEANUP_ACTION = HostAction("cleanup")


class HostAgent(IHostAggregate):
    def __init__(
        self,
        setup_cap: IHostSetupProtocol,
        cleanup_cap: IHostCleanupProtocol,
    ) -> None:
        self._setup = setup_cap
        self._cleanup = cleanup_cap

    def dispatch(self, request: HostRequest) -> HostResult:
        if request.action == _SETUP_ACTION:
            return self._setup.setup(request.subdir)
        if request.action == _CLEANUP_ACTION:
            paths = request.paths if request.paths is not None else []
            return self._cleanup.cleanup(paths)
        raise HostError(f"host: unknown action {request.action!r}")

    @classmethod
    def create(
        cls,
        setup_cap: IHostSetupProtocol,
        cleanup_cap: IHostCleanupProtocol,
    ) -> HostAgent:
        return cls(setup_cap=setup_cap, cleanup_cap=cleanup_cap)

    def __repr__(self) -> str:
        return "HostAgent()"
