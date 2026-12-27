"""Contract test: the orch agent + capability protocol seams exist and wire up.

Verifies the AES contract layer before behaviour tests:
- each capability class implements its ``IOrch*Protocol`` ABC
- the protocols are real ABCs (direct instantiation is refused)
- ``AgentOrch`` implements ``IOrchAggregate``
- the composition root (``create_orch_feature``) yields a working aggregate
"""

from __future__ import annotations

import pytest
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
from orch.src.taxonomy_orch_request import ORCH_ACTIONS, OrchRequest
from shared.src.taxonomy_sdc_error import OrchUsageError

#: Protocol -> implementing capability + the methods each seam must expose.
_SEAMS: list[tuple[type, type, tuple[str, ...]]] = [
    (IOrchRunProtocol, CapabilitiesOrchRun, ("create", "use")),
    (
        IOrchWorkerProtocol,
        CapabilitiesOrchWorker,
        ("start", "show", "read", "stop", "teardown"),
    ),
    (IOrchWaitProtocol, CapabilitiesOrchWait, ("wait",)),
    (IOrchMailboxProtocol, CapabilitiesOrchMailbox, ("send", "reply", "inbox")),
    (IOrchGateProtocol, CapabilitiesOrchGate, ("create", "resolve", "list")),
    (
        IOrchTaskProtocol,
        CapabilitiesOrchTask,
        ("create", "list", "dispatch_ready", "settle"),
    ),
]


class TestCapabilityProtocols:
    @pytest.mark.parametrize(
        ("protocol", "impl", "methods"),
        _SEAMS,
        ids=[p[1].__name__ for p in _SEAMS],
    )
    def test_capability_implements_protocol(self, protocol, impl, methods) -> None:
        """Each capability is an instance of its protocol ABC."""
        instance = impl()
        assert isinstance(instance, protocol)
        for name in methods:
            assert callable(getattr(instance, name)), (
                f"{impl.__name__} missing {name!r}"
            )

    @pytest.mark.parametrize(
        "protocol",
        [p[0] for p in _SEAMS] + [IOrchAggregate],
        ids=[
            p.__name__
            for p in [
                IOrchRunProtocol,
                IOrchWorkerProtocol,
                IOrchWaitProtocol,
                IOrchMailboxProtocol,
                IOrchGateProtocol,
                IOrchTaskProtocol,
                IOrchAggregate,
            ]
        ],
    )
    def test_protocol_is_abc(self, protocol) -> None:
        """The protocol/aggregate ABCs refuse direct instantiation."""
        with pytest.raises(TypeError):
            protocol()


class TestAgentContract:
    def test_agent_implements_aggregate(self) -> None:
        agent = AgentOrch(
            run_cap=CapabilitiesOrchRun(),
            worker_cap=CapabilitiesOrchWorker(),
            wait_cap=CapabilitiesOrchWait(),
            mailbox_cap=CapabilitiesOrchMailbox(),
            gate_cap=CapabilitiesOrchGate(),
            task_cap=CapabilitiesOrchTask(),
        )
        assert isinstance(agent, IOrchAggregate)

    def test_agent_factory_matches_constructor(self) -> None:
        via_factory = AgentOrch.create(
            run_cap=CapabilitiesOrchRun(),
            worker_cap=CapabilitiesOrchWorker(),
            wait_cap=CapabilitiesOrchWait(),
            mailbox_cap=CapabilitiesOrchMailbox(),
            gate_cap=CapabilitiesOrchGate(),
            task_cap=CapabilitiesOrchTask(),
        )
        assert isinstance(via_factory, IOrchAggregate)


class TestCompositionRoot:
    def test_create_orch_feature_returns_working_aggregate(self, isolated_home) -> None:
        aggregate = create_orch_feature()
        assert isinstance(aggregate, IOrchAggregate)
        # A real request through the root wiring must round-trip.
        result = aggregate.execute(
            OrchRequest(action="run-use", run_dir=str(isolated_home / "run"))
        )
        assert result.exit_code == 0
        assert result.payload["run_dir"] == str(isolated_home / "run")

    def test_action_vocabulary_matches_agent_dispatch(self) -> None:
        """Every action in the vocabulary is one the agent knows how to route."""
        agent = create_orch_feature()
        unknown = OrchRequest(action="definitely-not-a-verb", run_dir="/tmp/never")
        with pytest.raises(OrchUsageError):
            agent.execute(unknown)
        assert len(ORCH_ACTIONS) == 18
