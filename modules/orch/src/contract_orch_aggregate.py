"""Orch-domain aggregate contract (AES contract layer, ABC trait).

Single entry point for the orchestration agent: dispatch an
``OrchRequest`` across the six capability seams by action. The surface
calls ``execute`` with an ``OrchRequest`` and gets an ``OrchResult``
back.
"""

from __future__ import annotations

from abc import ABC, abstractmethod

from orch.src.taxonomy_orch_request import OrchRequest, OrchResult


class IOrchAggregate(ABC):
    """Single entry point over the orchestration agent orchestrator."""

    @abstractmethod
    def execute(self, request: OrchRequest) -> OrchResult:
        """Route the orchestration request to the correct capability by action."""
        ...
