"""Smoke test: the orch agent boots and responds (<5s).

Proves the AgentOrch wiring starts and executes a couple of cheap verbs
through the run + mailbox seams. Must stay fast — no subprocesses, no
polling.
"""

from __future__ import annotations

from orch.src.agent_orch_orchestrator import AgentOrch
from orch.src.capabilities_orch_gate import CapabilitiesOrchGate
from orch.src.capabilities_orch_mailbox import CapabilitiesOrchMailbox
from orch.src.capabilities_orch_run import CapabilitiesOrchRun
from orch.src.capabilities_orch_task import CapabilitiesOrchTask
from orch.src.capabilities_orch_wait import CapabilitiesOrchWait
from orch.src.capabilities_orch_worker import CapabilitiesOrchWorker
from orch.src.taxonomy_orch_request import OrchRequest


def _agent() -> AgentOrch:
    return AgentOrch(
        run_cap=CapabilitiesOrchRun(),
        worker_cap=CapabilitiesOrchWorker(),
        wait_cap=CapabilitiesOrchWait(),
        mailbox_cap=CapabilitiesOrchMailbox(),
        gate_cap=CapabilitiesOrchGate(),
        task_cap=CapabilitiesOrchTask(),
    )


class TestSmokeAgentOrchBoots:
    def test_agent_constructs(self) -> None:
        agent = _agent()
        assert callable(agent.execute)
        assert repr(agent) == "AgentOrch()"

    def test_run_lifecycle_boot(self, isolated_home) -> None:
        agent = _agent()
        create = agent.execute(
            OrchRequest(
                action="run-create",
                repo="test-repo",
                objective="test objective",
            )
        )
        assert create.exit_code == 0
        assert create.payload["created"] is True
        # The Run dir resolves under develop/<repo>/orch/.
        assert "orch" in create.payload["run_dir"]
        assert "test-repo" in create.payload["run_dir"]

        # Resume the same Run by its explicit path (repo-resolve creates "current").
        resume = agent.execute(
            OrchRequest(
                action="run-use",
                run_dir=create.payload["run_dir"],
            )
        )
        assert resume.exit_code == 0
        assert resume.payload["run_dir"] == create.payload["run_dir"]
        assert resume.payload["objective"] == "test objective"

    def test_mailbox_boot(self, isolated_home) -> None:
        agent = _agent()
        run = str(isolated_home / "run")
        sent = agent.execute(
            OrchRequest(
                action="send",
                run_dir=run,
                to="coordinator",
                from_agent="w1",
                mtype="report",
                body="boot",
            )
        )
        assert sent.exit_code == 0
        inbox = agent.execute(
            OrchRequest(action="inbox", run_dir=run, from_agent="coordinator")
        )
        assert inbox.exit_code == 0
        assert inbox.payload["count"] == 1
        assert inbox.payload["messages"][0]["body"] == "boot"
