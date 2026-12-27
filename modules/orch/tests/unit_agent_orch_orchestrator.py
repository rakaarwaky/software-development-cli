"""Tests for AgentOrch routing and the six capability families.

Covers the agent dispatch table (every ORCH_ACTION routes to the right
capability and an unknown action raises the classified usage error) and
the surface-visible behaviour of run / mailbox / gate / task / worker
capabilities.
"""

from __future__ import annotations

import json
import subprocess
import time
from pathlib import Path
from typing import Any

import pytest
from orch.src.agent_orch_orchestrator import AgentOrch
from orch.src.capabilities_orch_gate import CapabilitiesOrchGate
from orch.src.capabilities_orch_mailbox import CapabilitiesOrchMailbox
from orch.src.capabilities_orch_run import CapabilitiesOrchRun
from orch.src.capabilities_orch_task import CapabilitiesOrchTask
from orch.src.capabilities_orch_wait import CapabilitiesOrchWait
from orch.src.capabilities_orch_worker import CapabilitiesOrchWorker
from orch.src.taxonomy_orch_request import ORCH_ACTIONS, OrchRequest
from shared.src.taxonomy_sdc_error import OrchUsageError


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


# ─── Agent routing ─────────────────────────────────────────────────


def _action_request(action: str, run_dir: str) -> OrchRequest:
    """Build a valid request for each action so routing can be exercised."""
    base: dict[str, object] = {"action": action, "run_dir": run_dir}
    if action in ("worker-show", "worker-read", "worker-stop", "worker-wait"):
        base["worker"] = "ghost"
    if action == "worker-wait":
        base["timeout_s"] = 1
        base["poll_s"] = 1
    if action == "worker-start":
        base["worker"] = "w1"
        base["cli"] = "/bin/true"
        base["spec"] = "do x"
    if action in ("gate-create",):
        base["gate"] = "1"
        base["subject"] = "s"
    if action in ("gate-resolve",):
        base["gate"] = "1"
        base["resolution"] = "approved"
    if action in ("task-create",):
        base["tasks"] = json.dumps(
            {"tasks": [{"id": "t1", "subject": "a", "depends_on": []}]}
        )
    if action in ("task-settle",):
        base["task_id"] = "t1"
        base["outcome"] = "succeeded"
    if action in ("send",):
        base["to"] = "coordinator"
        base["from_agent"] = "w1"
        base["mtype"] = "report"
        base["body"] = "hello"
    if action in ("reply",):
        base["to"] = "w1"
        base["from_agent"] = "coordinator"
        base["body"] = "re"
    if action in ("inbox",):
        base["from_agent"] = "coordinator"
    if action in ("run-create", "run-use"):
        base["repo"] = "my-repo"
    # OrchRequest has a flat str/int/bool schema; cast the mixed dict.
    kwargs: dict[str, Any] = {str(k): v for k, v in base.items()}
    return OrchRequest(**kwargs)


class TestAgentRouting:
    def test_unknown_action_raises(self, agent, isolated_home):
        with pytest.raises(OrchUsageError):
            agent.execute(
                OrchRequest(action="bogus", run_dir=str(isolated_home / "run"))
            )

    def test_every_orch_action_is_routable(self, agent, isolated_home):
        run = str(isolated_home / "run")
        for action in ORCH_ACTIONS:
            result = agent.execute(_action_request(action, run))
            assert result.exit_code == 0, f"{action} failed: {result.payload}"


# ─── Run capability ────────────────────────────────────────────────


class TestRunCapability:
    def test_run_create_writes_manifest(self, agent, isolated_home):
        result = agent.execute(
            OrchRequest(action="run-create", repo="my-repo", objective="build X")
        )
        assert result.exit_code == 0
        manifest = Path(result.payload["run_dir"]) / "run.json"
        data = json.loads(manifest.read_text(encoding="utf-8"))
        assert data["objective"] == "build X"
        assert data["status"] == "active"

    def test_run_use_resumes(self, agent, isolated_home):
        agent.execute(
            OrchRequest(action="run-create", repo="my-repo", objective="build X")
        )
        result = agent.execute(OrchRequest(action="run-use", repo="my-repo"))
        assert result.exit_code == 0
        assert result.payload["id"] == "current"

    def test_run_create_reports_created_true_for_fresh_run(self, agent, isolated_home):
        result = agent.execute(
            OrchRequest(action="run-create", repo="my-repo", objective="fresh")
        )
        assert result.payload["created"] is True
        # A second create on the same current Run reports created False.
        again = agent.execute(
            OrchRequest(action="run-create", repo="my-repo", objective="fresh")
        )
        assert again.payload["created"] is False


# ─── Mailbox capability ────────────────────────────────────────────


class TestMailboxCapability:
    def test_send_appends_to_inbox(self, agent, isolated_home):
        result = agent.execute(
            OrchRequest(
                action="send",
                run_dir=str(isolated_home / "run"),
                to="coordinator",
                from_agent="worker-1",
                mtype="worker_done",
                body="finished",
            )
        )
        assert result.exit_code == 0
        msgs = result.payload["sent"]
        assert msgs["to"] == "coordinator"

    def test_inbox_lists_messages(self, agent, isolated_home):
        agent.execute(
            OrchRequest(
                action="send",
                run_dir=str(isolated_home / "run"),
                to="coordinator",
                from_agent="w1",
                mtype="worker_done",
                body="done",
            )
        )
        result = agent.execute(
            OrchRequest(
                action="inbox",
                run_dir=str(isolated_home / "run"),
                from_agent="coordinator",
            )
        )
        assert result.payload["count"] == 1
        assert result.payload["messages"][0]["body"] == "done"

    def test_reply_requires_recipient(self, agent, isolated_home):
        with pytest.raises(OrchUsageError):
            agent.execute(
                OrchRequest(action="reply", run_dir=str(isolated_home / "run"))
            )

    def test_structured_payload(self, agent, isolated_home):
        result = agent.execute(
            OrchRequest(
                action="send",
                run_dir=str(isolated_home / "run"),
                to="coordinator",
                from_agent="w1",
                mtype="worker_done",
                body="done",
                payload=json.dumps({"taskId": "t1", "outcome": "succeeded"}),
            )
        )
        assert result.exit_code == 0

    def test_malformed_payload_raises(self, agent, isolated_home):
        with pytest.raises(OrchUsageError):
            agent.execute(
                OrchRequest(
                    action="send",
                    run_dir=str(isolated_home / "run"),
                    to="coordinator",
                    body="x",
                    payload="{not json",
                )
            )


# ─── Gate capability ───────────────────────────────────────────────


class TestGateCapability:
    def test_create_then_resolve(self, agent, isolated_home):
        agent.execute(
            OrchRequest(
                action="gate-create",
                run_dir=str(isolated_home / "run"),
                gate="1",
                subject="cap reached",
            )
        )
        result = agent.execute(
            OrchRequest(
                action="gate-resolve",
                run_dir=str(isolated_home / "run"),
                gate="1",
                resolution="approved",
            )
        )
        assert result.payload["state"] == "resolved"

    def test_resolve_open_only(self, agent, isolated_home):
        with pytest.raises(OrchUsageError):
            agent.execute(
                OrchRequest(
                    action="gate-resolve",
                    run_dir=str(isolated_home / "run"),
                    gate="99",
                    resolution="approved",
                )
            )

    def test_invalid_resolution_raises(self, agent, isolated_home):
        agent.execute(
            OrchRequest(
                action="gate-create",
                run_dir=str(isolated_home / "run"),
                gate="1",
                subject="x",
            )
        )
        with pytest.raises(OrchUsageError):
            agent.execute(
                OrchRequest(
                    action="gate-resolve",
                    run_dir=str(isolated_home / "run"),
                    gate="1",
                    resolution="maybe",
                )
            )

    def test_gate_list_shows_open(self, agent, isolated_home):
        agent.execute(
            OrchRequest(
                action="gate-create",
                run_dir=str(isolated_home / "run"),
                gate="1",
                subject="x",
            )
        )
        result = agent.execute(
            OrchRequest(action="gate-list", run_dir=str(isolated_home / "run"))
        )
        assert result.payload["open_count"] == 1


# ─── Task capability ───────────────────────────────────────────────


class TestTaskCapability:
    def _mk(self, agent, run_dir: str) -> None:
        agent.execute(
            OrchRequest(
                action="task-create",
                run_dir=run_dir,
                tasks=json.dumps(
                    {
                        "tasks": [
                            {"id": "t1", "subject": "a", "depends_on": []},
                            {"id": "t2", "subject": "b", "depends_on": ["t1"]},
                        ]
                    }
                ),
            )
        )

    def test_create_normalises_ids(self, agent, isolated_home):
        run_dir = str(isolated_home / "run")
        agent.execute(
            OrchRequest(
                action="task-create",
                run_dir=run_dir,
                tasks=json.dumps({"tasks": [{"subject": "a"}]}),
            )
        )
        result = agent.execute(OrchRequest(action="task-list", run_dir=run_dir))
        assert result.payload["tasks"][0]["id"] == "t1"

    def test_dispatch_ready_only_first(self, agent, isolated_home):
        run_dir = str(isolated_home / "run")
        self._mk(agent, run_dir)
        result = agent.execute(
            OrchRequest(action="task-dispatch-ready", run_dir=run_dir)
        )
        assert result.payload["ready"] == ["t1"]

    def test_settle_updates_status(self, agent, isolated_home):
        run_dir = str(isolated_home / "run")
        self._mk(agent, run_dir)
        agent.execute(
            OrchRequest(
                action="task-settle",
                run_dir=run_dir,
                task_id="t1",
                outcome="succeeded",
            )
        )
        result = agent.execute(
            OrchRequest(action="task-dispatch-ready", run_dir=run_dir)
        )
        assert result.payload["ready"] == ["t2"]

    def test_settle_inferred_from_signal(self, agent, isolated_home):
        run_dir = str(isolated_home / "run")
        self._mk(agent, run_dir)
        (Path(run_dir) / "t1.done.json").write_text(
            json.dumps({"outcome": "succeeded", "summary": "ok"}), encoding="utf-8"
        )
        result = agent.execute(
            OrchRequest(action="task-settle", run_dir=run_dir, task_id="t1")
        )
        assert result.payload["outcome"] == "succeeded"

    def test_malformed_tasks_raises(self, agent, isolated_home):
        with pytest.raises(OrchUsageError):
            agent.execute(
                OrchRequest(
                    action="task-create",
                    run_dir=str(isolated_home / "run"),
                    tasks="{bad json",
                )
            )


# ─── Worker capability (non-spawning paths) ────────────────────────


class TestWorkerCapability:
    def test_show_missing_worker(self, agent, isolated_home):
        result = agent.execute(
            OrchRequest(
                action="worker-show",
                run_dir=str(isolated_home / "run"),
                worker="ghost",
            )
        )
        assert result.payload["alive"] is False
        assert result.payload["state"] == "settled"

    def test_read_missing_log(self, agent, isolated_home):
        result = agent.execute(
            OrchRequest(
                action="worker-read",
                run_dir=str(isolated_home / "run"),
                worker="ghost",
                tail_lines=5,
            )
        )
        assert result.payload["lines"] == ""

    def test_wait_times_out_when_running(self, agent, isolated_home):
        # A live process with no signal file times out (not "exited").
        # Use a real sleeper so the PID is genuinely alive, proving the
        # timed-out branch is distinct from the crashed (exited) branch.
        proc = subprocess.Popen(["sleep", "1"])
        try:
            from orch.src.utility_orch_helper import write_pid

            run_dir = str(isolated_home / "run")
            from orch.src.utility_orch_helper import materialize_run_dir

            d = materialize_run_dir(run_dir, "")
            write_pid(d, "ghost", proc.pid, started_at=time.time())
            result = agent.execute(
                OrchRequest(
                    action="worker-wait",
                    run_dir=str(isolated_home / "run"),
                    worker="ghost",
                    timeout_s=1,
                    poll_s=1,
                )
            )
            assert result.payload["state"] == "running"
            assert result.payload["timed_out"] is True
            assert result.payload["crashed"] is False
        finally:
            proc.terminate()
            proc.wait()

    def test_wait_exited_when_pid_gone_without_signal(self, agent, isolated_home):
        # DR-S2-007: a dead PID with no signal file is "exited" (crashed),
        # never a silent timeout.
        from orch.src.utility_orch_helper import materialize_run_dir, write_pid

        run_dir = str(isolated_home / "run")
        d = materialize_run_dir(run_dir, "")
        write_pid(d, "dead", 999999, started_at=time.time())  # nonexistent pid
        result = agent.execute(
            OrchRequest(
                action="worker-wait",
                run_dir=str(isolated_home / "run"),
                worker="dead",
                timeout_s=1,
                poll_s=1,
            )
        )
        assert result.payload["state"] == "exited"
        assert result.payload["crashed"] is True
        assert result.payload["timed_out"] is False

    def test_wait_blocked_when_signal_blocked(self, agent, isolated_home):
        from orch.src.utility_orch_helper import materialize_run_dir, write_json_file

        run_dir = str(isolated_home / "run")
        d = materialize_run_dir(run_dir, "")
        write_json_file(Path(d) / "b.blocked.json", {"message": "need creds"})
        result = agent.execute(
            OrchRequest(
                action="worker-wait",
                run_dir=str(isolated_home / "run"),
                worker="b",
                timeout_s=1,
                poll_s=1,
            )
        )
        assert result.payload["state"] == "blocked"
        assert result.payload["message"] == "need creds"
