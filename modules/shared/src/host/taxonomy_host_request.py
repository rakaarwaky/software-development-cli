"""Host-domain request/response VOs (AES taxonomy layer).

Pure-data VOs for the host helper contract. The CLI surface builds a
``HostRequest`` from argv; the capability returns a ``HostResult``.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import NewType

from shared.src.common.taxonomy_sdc_vo import SkillSubdir

HostAction = NewType("HostAction", str)
"""One of ``setup``, ``cleanup``, or ``scratch``."""


@dataclass(frozen=True)
class HostRequest:
    """Request dispatched to the host capability."""

    action: HostAction
    subdir: SkillSubdir = ""
    paths: list[str] | None = None


@dataclass(frozen=True)
class HostResult:
    """Result returned by the host capability."""

    python: str = ""
    scratch_dir: str = ""
    run_id: str = ""
    failed_count: int = 0


@dataclass(frozen=True)
class HostActionResult:
    path: str = ""
    run_id: str = ""