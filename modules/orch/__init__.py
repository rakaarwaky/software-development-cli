"""Orch (orchestration) feature crate — taxonomy, contract, capabilities, agent, root layers.

Re-exports the crate's public names so ``from orch import *`` works; the
``__all__`` below is the single public interface of the feature.
"""

from orch.src.agent_orch_orchestrator import AgentOrch
from orch.src.capabilities_orch_gate import CapabilitiesOrchGate
from orch.src.capabilities_orch_mailbox import CapabilitiesOrchMailbox
from orch.src.capabilities_orch_run import CapabilitiesOrchRun
from orch.src.capabilities_orch_task import CapabilitiesOrchTask
from orch.src.capabilities_orch_wait import CapabilitiesOrchWait
from orch.src.capabilities_orch_worker import CapabilitiesOrchWorker
from orch.src.contract_orch_aggregate import IOrchAggregate
from orch.src.contract_orch_protocol import (
    IOrchGateProtocol,
    IOrchMailboxProtocol,
    IOrchRunProtocol,
    IOrchTaskProtocol,
    IOrchWaitProtocol,
    IOrchWorkerProtocol,
)
from orch.src.root_orch_container import create_orch_feature
from orch.src.taxonomy_orch_request import ORCH_ACTIONS, OrchRequest, OrchResult

__all__ = [
    "ORCH_ACTIONS",
    "AgentOrch",
    "CapabilitiesOrchGate",
    "CapabilitiesOrchMailbox",
    "CapabilitiesOrchRun",
    "CapabilitiesOrchTask",
    "CapabilitiesOrchWait",
    "CapabilitiesOrchWorker",
    "IOrchAggregate",
    "IOrchGateProtocol",
    "IOrchMailboxProtocol",
    "IOrchRunProtocol",
    "IOrchTaskProtocol",
    "IOrchWaitProtocol",
    "IOrchWorkerProtocol",
    "OrchRequest",
    "OrchResult",
    "create_orch_feature",
]
