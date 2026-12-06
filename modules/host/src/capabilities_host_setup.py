"""Host setup capability (AES capabilities layer).

Implements IHostSetupProtocol: creates the per-repo artifact root under
~/develop/<repo_slug>/<subdir>/ and returns setup info.
"""

from __future__ import annotations

from host.src.contract_host_protocol import IHostSetupProtocol
from host.src.taxonomy_host_request import HostResult
from host.src.utility_host_helper import (
    make_setup_result,
    resolve_subdir,
)
from shared.src.taxonomy_sdc_constant import VALID_SKILL_SUBDIRS
from shared.src.taxonomy_sdc_error import HostError
from shared.src.taxonomy_sdc_vo import SkillSubdir
from shared.src.utility_sdc_common import repo_slug

# ─── Block 1: Module Declaration ───────────────────────────────────────


class CapabilitiesHostSetup(IHostSetupProtocol):
    """Setup artifact root capability."""

    # ─── Block 2: Module Contract ──────────────────────────────────────

    def setup(self, subdir: SkillSubdir) -> HostResult:
        if subdir not in VALID_SKILL_SUBDIRS:
            raise HostError(f"host: unknown subdir {subdir!r}")
        validated = resolve_subdir(subdir)
        return make_setup_result(validated, slug=repo_slug())

    # ─── Block 3: Module Helpers ───────────────────────────────────────

    def __repr__(self) -> str:
        return "CapabilitiesHostSetup()"
