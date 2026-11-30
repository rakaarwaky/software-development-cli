"""Host actions capability (scratch path resolution)."""

from __future__ import annotations

from pathlib import Path

from shared.src.host.contract_host_protocol import IHostScratchProtocol
from shared.src.host.taxonomy_host_request import HostActionResult
from shared.src.host.utility_host_helper import develop_root, make_run_id, repo_slug


class CapabilitiesHostActions(IHostScratchProtocol):
    def scratch(self, subdir: str, run_id: str = "") -> HostActionResult:
        if not run_id:
            run_id = make_run_id()
        slug = repo_slug()
        path = develop_root() / slug / subdir / run_id
        path.mkdir(parents=True, exist_ok=True)
        return HostActionResult(path=str(path), run_id=run_id)

    def __repr__(self) -> str:
        return "CapabilitiesHostActions()"