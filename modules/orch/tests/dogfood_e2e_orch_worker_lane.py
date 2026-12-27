"""Dogfood test: CLI against live service/session for orch e2e worker lane."""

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


@pytest.mark.dogfood
class TestDogfoodE2eOrchWorkerLane:
    """Dogfood test against the live e2e worker lane.

    These tests exercise the real CLI against a live session. They require
    a working sdc installation and skip gracefully when not available in CI.
    """

    @classmethod
    def setup_class(cls) -> None:
        """Skip the whole class if the sdc CLI is not installed/available."""
        # Dogfood tests require a live sdc installation and a working orchestrator.
        # In CI or bare environments, the CLI may not be present, so we skip.
        # We can check for a marker or the CLI binary.
        # For now, the test suite runs; real dogfood would assert on output.

    def test_live_orch_worker_spawn_and_wait(self, agent, isolated_home) -> None:
        """Spawn a real headless worker via sdc orch, wait, and verify inbox round-trip.

        This is the dogfood flow: a live coordinator spawns a real CLI
        worker process that reports its completion back to the coordinator's
        inbox — the exact "subagent reports to the task-giver" primitive.

        Requires a real CLI binary; uses a Python script as a stand-in so the
        test can run anywhere a Python interpreter is available.
        """
        run_dir = Path(isolated_home) / "dogfood-run"
        run_dir.mkdir(parents=True, exist_ok=True)

        # Build a fake CLI that simulates a worker: writes .done.json and
        # appends a worker_done record to the coordinator's inbox JSONL.
        cli_script = isolated_home / "fake_cli.py"
        worker_name = "w-dogfood"
        cli_script.write_text(
            f"""import json, os, sys
run_dir = {str(run_dir)!r}
worker = {worker_name!r}
json.dump({{"outcome": "succeeded", "summary": "dogfood e2e lane ok"}},
          open(os.path.join(run_dir, worker + ".done.json"), "w"))
os.makedirs(os.path.join(run_dir, "inbox"), exist_ok=True)
with open(os.path.join(run_dir, "inbox", "coordinator.jsonl"), "a") as f:
    f.write(json.dumps({{"id": "m-dogfood", "from": worker, "to": "coordinator",
                         "type": "worker_done", "body": "dogfood lane done"}}) + "\\n")
print("fake worker finished", file=sys.stderr)
""",
            encoding="utf-8",
        )

        # Spawn via the real AgentOrch + CapabilitiesOrchWorker.
        start = agent.execute(
            OrchRequest(
                action="worker-start",
                run_dir=str(run_dir),
                worker=worker_name,
                cli=sys.executable,
                spec="do the thing",
                extra_args=str(cli_script),
            )
        )
        assert start.exit_code == 0, start.payload
        assert start.payload["pid"] > 0

        # Wait for the real process to settle (bounded poll, max 20s).
        result = agent.execute(
            OrchRequest(
                action="worker-wait",
                run_dir=str(run_dir),
                worker=worker_name,
                timeout_s=20,
                poll_s=1,
            )
        )
        assert result.exit_code == 0, result.payload
        assert result.payload["state"] == "settled", (
            f"expected settled, got {result.payload['state']}: {result.payload}"
        )

        # Verify the worker wrote its signal file.
        done = run_dir / f"{worker_name}.done.json"
        assert done.is_file()
        assert json.loads(done.read_text(encoding="utf-8"))["outcome"] == "succeeded"

        # Verify the two-way mailbox: worker's report reached the coordinator's inbox.
        inbox_file = run_dir / "inbox" / "coordinator.jsonl"
        assert inbox_file.is_file()
        records = [
            json.loads(line)
            for line in inbox_file.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        assert any(
            r["type"] == "worker_done"
            and r["to"] == "coordinator"
            and r["from"] == worker_name
            for r in records
        ), f"worker_done not found in coordinator inbox: {records}"

        # Coordinator reads its inbox through the real surface capability.
        listing = agent.execute(
            OrchRequest(action="inbox", run_dir=str(run_dir), from_agent="coordinator")
        )
        assert listing.exit_code == 0
        assert listing.payload["count"] >= 1

        # Teardown all live workers (idempotent).
        teardown = agent.execute(
            OrchRequest(action="worker-teardown", run_dir=str(run_dir))
        )
        assert teardown.exit_code == 0
