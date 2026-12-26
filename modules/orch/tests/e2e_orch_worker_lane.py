"""End-to-end smoke test for the orch lane with a real worker process.

Proves the two-way lane with a real OS process: a fake headless CLI
(a python script written by the test) that, given its spec, writes its
``.done.json`` and appends a ``worker_done`` report to the
coordinator's inbox file — exactly the "subagent reports to the
task-giver" flow.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest
from orch.src.agent_orch_orchestrator import AgentOrch
from orch.src.capabilities_orch_gate import CapabilitiesOrchGate
from orch.src.capabilities_orch_mailbox import CapabilitiesOrchMailbox
from orch.src.capabilities_orch_run import CapabilitiesOrchRun
from orch.src.capabilities_orch_task import CapabilitiesOrchTask
from orch.src.capabilities_orch_wait import CapabilitiesOrchWait
from orch.src.capabilities_orch_worker import CapabilitiesOrchWorker
from orch.src.taxonomy_orch_request import OrchRequest


@pytest.fixture()
def agent():
    return AgentOrch(
        run_cap=CapabilitiesOrchRun(),
        worker_cap=CapabilitiesOrchWorker(),
        wait_cap=CapabilitiesOrchWait(),
        mailbox_cap=CapabilitiesOrchMailbox(),
        gate_cap=CapabilitiesOrchGate(),
        task_cap=CapabilitiesOrchTask(),
    )


def _write_fake_cli(cli_path: Path, run_dir: Path, worker: str) -> None:
    """Write a real headless-CLI stand-in that honours the signal contract."""
    cli_path.write_text(
        f"""import json, os, sys
run_dir = {str(run_dir)!r}
worker = {worker!r}
# signal contract
json.dump({{"outcome": "succeeded", "summary": "did the thing"}},
          open(os.path.join(run_dir, worker + ".done.json"), "w"))
# two-way: report back to the coordinator's inbox file
os.makedirs(os.path.join(run_dir, "inbox"), exist_ok=True)
with open(os.path.join(run_dir, "inbox", "coordinator.jsonl"), "a") as f:
    f.write(json.dumps({{"id": "m-e2e", "from": worker, "to": "coordinator",
                         "type": "worker_done", "body": "task done", "at": "now"}}) + "\\n")
print("fake cli finished", file=sys.stderr)
""",
        encoding="utf-8",
    )


class TestE2eWorkerLane:
    def test_worker_reports_back_to_coordinator(self, agent, isolated_home):
        run_dir = Path(isolated_home) / "run"
        run_dir.mkdir(parents=True)
        cli = isolated_home / "fake_cli.py"
        _write_fake_cli(cli, run_dir, "w1")

        # Spawn the worker; it writes .done.json + a worker_done inbox record.
        start = agent.execute(
            OrchRequest(
                action="worker-start",
                run_dir=str(run_dir),
                worker="w1",
                cli=sys.executable,
                spec="do the thing",
                extra_args=str(cli),
            )
        )
        assert start.exit_code == 0
        assert start.payload["pid"] > 0

        # Wait for the real process to settle.
        result = agent.execute(
            OrchRequest(
                action="worker-wait",
                run_dir=str(run_dir),
                worker="w1",
                timeout_s=20,
                poll_s=1,
            )
        )
        assert result.payload["state"] == "settled", result.payload

        done = run_dir / "w1.done.json"
        assert done.exists()
        assert json.loads(done.read_text(encoding="utf-8"))["outcome"] == "succeeded"

        # The two-way lane: the worker's report reached the coordinator inbox.
        inbox = run_dir / "inbox" / "coordinator.jsonl"
        assert inbox.is_file()
        recs = [
            json.loads(l)
            for l in inbox.read_text(encoding="utf-8").splitlines()
            if l.strip()
        ]
        assert any(
            r["type"] == "worker_done" and r["to"] == "coordinator" for r in recs
        )

        # Coordinator reads its inbox through the surface capability.
        listing = agent.execute(
            OrchRequest(action="inbox", run_dir=str(run_dir), from_agent="coordinator")
        )
        assert listing.payload["count"] >= 1

        # Coordinator replies back to the worker.
        agent.execute(
            OrchRequest(
                action="reply",
                run_dir=str(run_dir),
                to="w1",
                from_agent="coordinator",
                body="great, next task",
            )
        )
        worker_inbox = run_dir / "inbox" / "w1.jsonl"
        assert worker_inbox.is_file()
        assert (
            json.loads(worker_inbox.read_text(encoding="utf-8").splitlines()[-1])[
                "type"
            ]
            == "reply"
        )
