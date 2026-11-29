"""Host-domain capability contracts (AES contract layer, ABC).

Two rich capability seams for the host helper feature:
  IHostSetupProtocol   — create the per-repo artifact root and return setup info
  IHostCleanupProtocol — unlink file paths, skipping missing ones
  IHostScratchProtocol — resolve and create scratch path
"""

from __future__ import annotations

from abc import ABC, abstractmethod

from shared.src.common.taxonomy_sdc_vo import SkillSubdir
from shared.src.host.taxonomy_host_request import HostActionResult, HostResult


class IHostSetupProtocol(ABC):
    """Setup artifact root capability seam."""

    @abstractmethod
    def setup(self, subdir: SkillSubdir) -> HostResult:
        """Create ~/.agents/develop/<repo>/<subdir>/ and return setup info."""
        ...


class IHostCleanupProtocol(ABC):
    """Cleanup paths capability seam."""

    @abstractmethod
    def cleanup(self, paths: list[str]) -> HostResult:
        """Unlink each path; missing paths are skipped silently."""
        ...


class IHostScratchProtocol(ABC):
    """Scratch path resolution capability seam."""

    @abstractmethod
    def scratch(self, subdir: str, run_id: str = "") -> HostActionResult:
        """Resolve and create a scratch path for the given subdir/run_id."""
        ...


__all__ = [
    "IHostCleanupProtocol",
    "IHostScratchProtocol",
    "IHostSetupProtocol",
]

_layer_symbols = {
    "IHostCleanupProtocol": IHostCleanupProtocol,
    "IHostScratchProtocol": IHostScratchProtocol,
    "IHostSetupProtocol": IHostSetupProtocol,
}