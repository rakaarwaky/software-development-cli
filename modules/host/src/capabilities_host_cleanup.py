"""Host cleanup capability (AES capabilities layer).

Implements IHostCleanupProtocol: unlinks file paths and removes
directory paths (e.g. a run ``{id}`` folder) under the managed root,
skipping missing ones.
"""

from __future__ import annotations

from host.src.contract_host_protocol import IHostCleanupProtocol
from host.src.taxonomy_host_request import HostResult
from host.src.utility_host_helper import make_cleanup_result

# ─── Block 1: Module Declaration ───────────────────────────────────────


class CapabilitiesHostCleanup(IHostCleanupProtocol):
    """Cleanup paths capability."""

    # ─── Block 2: Module Contract ──────────────────────────────────────

    def cleanup(self, paths: list[str]) -> HostResult:
        return make_cleanup_result(paths)

    # ─── Block 3: Module Helpers ───────────────────────────────────────

    def __repr__(self) -> str:
        return "CapabilitiesHostCleanup()"
