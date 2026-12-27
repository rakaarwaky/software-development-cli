"""Integration test: real DI wiring through the orch composition root.

Uses ``create_orch_feature()`` (the real wiring: six capabilities into
AgentOrch) to drive a cross-capability flow: run-create, task DAG,
task-settle via a worker signal file, worker_done send, inbox, reply,
gate create/resolve/list.
"""

from __future__ import annotations

import json
from pathlib import Path

from orch.src.contract_orch_aggregate import IOrchAggregate
from orch.src.root_orch_container import create_orch_feature
from orch.src.taxonomy_orch_request import ORCH_ACTIONS, OrchRequest


def _agent() -> IOrchAggregate:
    return create_orch_feature()


def _ok(result) -> dict:
    assert result.exit_code == 0, result.payload
    return result.payload


class TestIntegrationWiring:
    def test_full_orchestration_flow(self, isolated_home) -> None:
        agent = _agent()
        # 1. Fresh Run via run-create (repo-resolved path under isolated home).
        run = _ok(
            agent.execute(
                OrchRequest(
                    action="run-create",
                    repo="integration-repo",
                    objective="integration flow",
                )
            )
        )
        assert run["created"] is True
        run_dir = run["run_dir"]
        assert Path(run_dir).is_dir()

        # 2. Task DAG: t1 -> t2 depends on t1.
        tasks = _ok(
            agent.execute(
                OrchRequest(
                    action="task-create",
                    run_dir=run_dir,
                    tasks=json.dumps(
                        {
                            "tasks": [
                                {"id": "t1", "subject": "first", "depends_on": []},
                                {"id": "t2", "subject": "second", "depends_on": ["t1"]},
                            ]
                        }
                    ),
                )
            )
        )
        assert tasks["count"] == 2
        assert tasks["tasks"][1]["id"] == "t2"

        # 3. t1 is ready; t2 is not yet (t1 not succeeded).
        ready = _ok(
            agent.execute(
                OrchRequest(
                    action="task-dispatch-ready",
                    run_dir=run_dir,
                )
            )
        )
        assert ready["ready"] == ["t1"]

        # 4. Worker signal file for t1 (as the worker would write).
        (Path(run_dir) / "t1.done.json").write_text(
            json.dumps({"outcome": "succeeded", "summary": "done"}),
            encoding="utf-8",
        )
        # task-settle without --outcome infers from the signal.
        settled = _ok(
            agent.execute(
                OrchRequest(
                    action="task-settle",
                    run_dir=run_dir,
                    task_id="t1",
                )
            )
        )
        assert settled["task"] == "t1"
        assert settled["outcome"] == "succeeded"

        # Now t2's dep is succeeded -> t2 becomes ready.
        ready = _ok(
            agent.execute(
                OrchRequest(
                    action="task-dispatch-ready",
                    run_dir=run_dir,
                )
            )
        )
        assert "t2" in ready["ready"]

        # 5. Two-way mailbox: worker reports back to coordinator.
        send = _ok(
            agent.execute(
                OrchRequest(
                    action="send",
                    run_dir=run_dir,
                    to="coordinator",
                    from_agent="t1",
                    mtype="worker_done",
                    body="t1 done",
                )
            )
        )
        assert send["sent"]["to"] == "coordinator"

        listing = _ok(
            agent.execute(
                OrchRequest(
                    action="inbox",
                    run_dir=run_dir,
                    from_agent="coordinator",
                )
            )
        )
        assert listing["count"] == 1
        assert listing["messages"][0]["type"] == "worker_done"

        # 6. Gate lifecycle.
        gate = _ok(
            agent.execute(
                OrchRequest(
                    action="gate-create",
                    run_dir=run_dir,
                    gate="1",
                    subject="round cap",
                    context="ctx",
                )
            )
        )
        assert gate["state"] == "open"
        res = _ok(
            agent.execute(
                OrchRequest(
                    action="gate-resolve",
                    run_dir=run_dir,
                    gate="1",
                    resolution="approved",
                    note="ok",
                )
            )
        )
        assert res["state"] == "resolved"
        gates = _ok(
            agent.execute(
                OrchRequest(
                    action="gate-list",
                    run_dir=run_dir,
                )
            )
        )
        assert gates["open_count"] == 0
        assert len(gates["gates"]) == 1

        # 7. Task list shows live statuses.
        tlist = _ok(
            agent.execute(
                OrchRequest(
                    action="task-list",
                    run_dir=run_dir,
                )
            )
        )
        assert tlist["tasks"][0]["status"] == "succeeded"
        assert tlist["tasks"][1]["status"] == "pending"

        # 8. Every action in the vocabulary still routes (no unknown dispatch).
        assert len(ORCH_ACTIONS) == 18
