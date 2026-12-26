"""Orch composition root — wires the six orchestration capabilities into AgentOrch."""

from __future__ import annotations

from orch.src.agent_orch_orchestrator import AgentOrch
from orch.src.capabilities_orch_gate import CapabilitiesOrchGate
from orch.src.capabilities_orch_mailbox import CapabilitiesOrchMailbox
from orch.src.capabilities_orch_run import CapabilitiesOrchRun
from orch.src.capabilities_orch_task import CapabilitiesOrchTask
from orch.src.capabilities_orch_wait import CapabilitiesOrchWait
from orch.src.capabilities_orch_worker import CapabilitiesOrchWorker
from orch.src.contract_orch_aggregate import IOrchAggregate
from orch.src.taxonomy_orch_request import ORCH_ACTIONS
from orch.src.utility_orch_helper import orch_usage_error


def _unknown_action(action: str) -> Exception:
    return orch_usage_error(
        f"orch: unknown action {action!r}; expected one of {', '.join(ORCH_ACTIONS)}"
    )


class OrchContainer:
    """Construct the orchestration capabilities and orchestrator (wiring only)."""

    def __init__(self) -> None:
        self._orchestrator = AgentOrch(
            run_cap=CapabilitiesOrchRun(),
            worker_cap=CapabilitiesOrchWorker(),
            wait_cap=CapabilitiesOrchWait(),
            mailbox_cap=CapabilitiesOrchMailbox(),
            gate_cap=CapabilitiesOrchGate(),
            task_cap=CapabilitiesOrchTask(),
        )

    @property
    def aggregate(self) -> IOrchAggregate:
        return self._orchestrator


def create_orch_feature() -> IOrchAggregate:
    """Fully-wired orchestration feature aggregate (factory for entry / DI)."""
    return OrchContainer().aggregate
