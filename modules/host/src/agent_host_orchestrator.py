"""Host agent orchestrator (AES agent layer).

Routes host requests to the correct capability: setup, cleanup, or scratch.
"""

from __future__ import annotations

from shared.src.common.taxonomy_sdc_error import HostError
from shared.src.host.contract_host_aggregate import IHostAggregate
from shared.src.host.contract_host_protocol import (
    IHostCleanupProtocol,
    IHostScratchProtocol,
    IHostSetupProtocol,
)
from shared.src.host.taxonomy_host_request import HostAction, HostRequest, HostResult

_SETUP_ACTION = HostAction("setup")
_CLEANUP_ACTION = HostAction("cleanup")
_SCRATCH_ACTION = HostAction("scratch")


class HostAgent(IHostAggregate):
    def __init__(
        self,
        setup_cap: IHostSetupProtocol,
        cleanup_cap: IHostCleanupProtocol,
        scratch_cap: IHostScratchProtocol | None = None,
    ) -> None:
        self._setup = setup_cap
        self._cleanup = cleanup_cap
        self._scratch = scratch_cap

    def dispatch(self, request: HostRequest) -> HostResult:
        if request.action == _SETUP_ACTION:
            return self._setup.setup(request.subdir)
        if request.action == _CLEANUP_ACTION:
            paths = request.paths if request.paths is not None else []
            return self._cleanup.cleanup(paths)
        if request.action == _SCRATCH_ACTION and self._scratch:
            result = self._scratch.scratch(request.subdir)
            return HostResult(scratch_dir=result.path, run_id=result.run_id)
        raise HostError(f"host: unknown action {request.action!r}")

    @classmethod
    def create(
        cls,
        setup_cap: IHostSetupProtocol,
        cleanup_cap: IHostCleanupProtocol,
        scratch_cap: IHostScratchProtocol | None = None,
    ) -> HostAgent:
        return cls(setup_cap=setup_cap, cleanup_cap=cleanup_cap, scratch_cap=scratch_cap)

    def __repr__(self) -> str:
        return "HostAgent()"