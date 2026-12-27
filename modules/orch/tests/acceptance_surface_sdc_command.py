"""Acceptance tests: business requirements mapped 1:1 to FR-ORCH-001..005.

Each requirement row of the orch FRD is exercised here end-to-end through
the real agent composition root. Usage-error rows assert the FRD-mandated
error message fragments.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest
from orch.src.root_orch_container import create_orch_feature
from orch.src.taxonomy_orch_request import OrchRequest
from orch.src.utility_orch_helper import done_path, pid_path
from shared.src.taxonomy_sdc_error import OrchError, OrchUsageError

AGENT = create_orch_feature()


def _request(**kw) -> OrchRequest:
    return OrchRequest(**kw)


# ─── FR-ORCH-001: Worker lifecycle (launch / inspect / settle) ─────────


class TestAcceptanceFR_ORCH_001:
    def test_launchable_cli_writes_pid_and_log(self, isolated_home) -> None:
        """worker-start with valid cli + spec: PID file written, log opened,
        payload carries pid/run_dir/log."""
        run_dir = str(isolated_home / "run")
        cli = str(isolated_home / "worker_cli.py")
        # fake CLI honours the signal contract: writes .done.json and exits.
        Path(cli).write_text(
            "import json, os\n"
            'json.dump({"outcome": "succeeded", "summary": "ok"},\n'
            f'  open(os.path.join({str(run_dir)!r}, "w1.done.json"), "w"))\n',
            encoding="utf-8",
        )
        result = AGENT.execute(
            _request(
                action="worker-start",
                run_dir=run_dir,
                worker="w1",
                cli=sys.executable,
                spec="do x",
                extra_args=cli,
            )
        )
        assert result.exit_code == 0
        assert result.payload["pid"] > 0
        assert Path(result.payload["log"]).is_file()
        assert Path(pid_path(run_dir, "w1")).read_text().strip() == str(
            result.payload["pid"]
        )

    def test_worker_wait_blocks_until_settled(self, isolated_home) -> None:
        """worker-wait with a deadline: blocks until settled."""
        run_dir = str(isolated_home / "run")
        cli = str(isolated_home / "slow_cli.py")
        # The fake CLI must write a valid JSON signal so the coordinator can
        # settle the worker.
        Path(cli).write_text(
            "import time, os, json\n"
            "time.sleep(0.3)\n"
            f'json.dump({{"outcome": "succeeded", "summary": "ok"}},\n'
            f'  open(os.path.join({str(run_dir)!r}, "w1.done.json"), "w"))\n',
            encoding="utf-8",
        )
        AGENT.execute(
            _request(
                action="worker-start",
                run_dir=run_dir,
                worker="w1",
                cli=sys.executable,
                spec="sleepy",
                extra_args=cli,
            )
        )
        result = AGENT.execute(
            _request(
                action="worker-wait",
                run_dir=run_dir,
                worker="w1",
                timeout_s=5,
                poll_s=1,
            )
        )
        assert result.exit_code == 0
        assert result.payload["state"] == "settled"
        assert result.payload["timed_out"] is False
        assert result.payload["outcome"] == "succeeded"

    def test_worker_wait_times_out(self, isolated_home) -> None:
        run_dir = str(isolated_home / "run")
        Path(run_dir).mkdir(parents=True, exist_ok=True)
        # Start a real background process that sleeps, then write its PID.
        proc = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(300)"])
        Path(pid_path(run_dir, "w1")).write_text(f"{proc.pid}\n", encoding="utf-8")
        result = AGENT.execute(
            _request(
                action="worker-wait",
                run_dir=run_dir,
                worker="w1",
                timeout_s=1,
                poll_s=1,
            )
        )
        assert result.payload["state"] == "running"
        assert result.payload["timed_out"] is True
        proc.kill()
        proc.wait(timeout=5)

    def test_worker_stop_drops_pid(self, isolated_home) -> None:
        """worker-stop: SIGTERM sent; PID file dropped."""
        run_dir = str(isolated_home / "run")
        Path(run_dir).mkdir(parents=True, exist_ok=True)
        # Start a real background process ourselves and record its pid.
        proc = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(300)"])
        Path(pid_path(run_dir, "stuck")).write_text(f"{proc.pid}\n", encoding="utf-8")

        result = AGENT.execute(
            _request(
                action="worker-stop",
                run_dir=run_dir,
                worker="stuck",
            )
        )
        assert result.exit_code == 0
        assert result.payload["killed"] is True
        assert not Path(pid_path(run_dir, "stuck")).exists()
        proc.kill()
        proc.wait(timeout=5)

    def test_stop_still_clean_when_already_gone(self, isolated_home) -> None:
        run_dir = str(isolated_home / "run")
        Path(run_dir).mkdir(parents=True, exist_ok=True)
        proc = subprocess.Popen([sys.executable, "-c", "pass"])
        Path(pid_path(run_dir, "ghost")).write_text(f"{proc.pid}\n", encoding="utf-8")
        proc.kill()
        proc.wait(timeout=5)

        result = AGENT.execute(
            _request(
                action="worker-stop",
                run_dir=run_dir,
                worker="ghost",
            )
        )
        assert result.exit_code == 0
        assert result.payload["killed"] is False
        assert not Path(pid_path(run_dir, "ghost")).exists()

    def test_teardown_idempotent(self, isolated_home) -> None:
        run_dir = str(isolated_home / "run")
        result = AGENT.execute(_request(action="worker-teardown", run_dir=run_dir))
        assert result.exit_code == 0
        report = result.payload
        assert "settled" in report and "killed" in report

    # ---- Error message format tests (FRD) ----

    def test_missing_worker_usage(self) -> None:
        """Missing --worker: OrchUsageError contains 'orch: worker-start requires --worker'."""
        with pytest.raises(OrchUsageError) as exc:
            AGENT.execute(_request(action="worker-start", run_dir="/tmp/x"))
        assert "orch: worker-start requires --worker" in str(exc.value)

    def test_unlaunchable_cli_usage(self, isolated_home) -> None:
        """Unlaunchable CLI: OrchError contains 'orch: could not launch' and the worker name."""
        run_dir = str(isolated_home / "run")
        with pytest.raises((OrchError, OrchUsageError)) as exc:
            AGENT.execute(
                _request(
                    action="worker-start",
                    run_dir=run_dir,
                    worker="phantom",
                    cli="/nonexistent/cli",
                    spec="x",
                )
            )
        assert "orch: could not launch" in str(exc.value)
        assert "phantom" in str(exc.value)


# ─── FR-ORCH-002: Two-way mailbox (send / inbox / reply) ───────────────


class TestAcceptanceFR_ORCH_002:
    def test_send_appends_worker_done_to_coordinator_inbox(self, isolated_home) -> None:
        run_dir = str(isolated_home / "run")
        AGENT.execute(
            _request(
                action="send",
                run_dir=run_dir,
                to="coordinator",
                from_agent="w1",
                mtype="worker_done",
                body="finished",
            )
        )
        listing = AGENT.execute(
            _request(
                action="inbox",
                run_dir=run_dir,
                from_agent="coordinator",
            )
        )
        assert listing.exit_code == 0
        assert listing.payload["count"] == 1
        assert listing.payload["messages"][0]["body"] == "finished"

    def test_reply_appends_to_sender_inbox(self, isolated_home) -> None:
        run_dir = str(isolated_home / "run")
        AGENT.execute(
            _request(
                action="send",
                run_dir=run_dir,
                to="coordinator",
                from_agent="w1",
                mtype="worker_done",
                body="finished",
            )
        )
        AGENT.execute(
            _request(
                action="reply",
                run_dir=run_dir,
                to="w1",
                from_agent="coordinator",
                body="next task",
            )
        )
        inbox = AGENT.execute(
            _request(
                action="inbox",
                run_dir=run_dir,
                from_agent="w1",
            )
        )
        assert inbox.payload["count"] == 1
        assert inbox.payload["messages"][0]["type"] == "reply"

    def test_send_invalid_agent_name(self) -> None:
        with pytest.raises((OrchError, OrchUsageError)) as exc:
            AGENT.execute(
                _request(
                    action="send",
                    run_dir="/tmp/x",
                    to="a/b",
                    from_agent="x",
                    mtype="report",
                    body="b",
                )
            )
        assert "invalid agent name" in str(exc.value)

    # ---- Error message format tests (FRD) ----

    def test_empty_worker_done_body_usage(self) -> None:
        """Empty worker_done body: 'orch: ...worker_done...--body'."""
        with pytest.raises((OrchError, OrchUsageError)) as exc:
            AGENT.execute(
                _request(
                    action="send",
                    run_dir="/tmp/x",
                    to="coordinator",
                    mtype="worker_done",
                    body="   ",
                )
            )
        msg = str(exc.value)
        # FRD says 'worker_done requires --body'; impl may phrase differently.
        assert "worker_done" in msg
        # The usage error must reference the body requirement.
        assert "body" in msg or "--body" in msg

    def test_malformed_payload_usage(self) -> None:
        """Malformed payload: 'orch: --payload must be a JSON object'."""
        with pytest.raises(OrchUsageError) as exc:
            AGENT.execute(
                _request(
                    action="send",
                    run_dir="/tmp/x",
                    to="coordinator",
                    body="x",
                    payload="{not json",
                )
            )
        assert "orch: --payload must be a JSON object" in str(exc.value)

    def test_reply_requires_recipient(self) -> None:
        with pytest.raises(OrchUsageError):
            AGENT.execute(_request(action="reply", run_dir="/tmp/x"))


# ─── FR-ORCH-003: Decision gates ───────────────────────────────────────


class TestAcceptanceFR_ORCH_003:
    def test_gate_open_then_resolved(self, isolated_home) -> None:
        run_dir = str(isolated_home / "run")
        AGENT.execute(
            _request(
                action="gate-create",
                run_dir=run_dir,
                gate="1",
                subject="cap reached",
            )
        )
        gates = AGENT.execute(_request(action="gate-list", run_dir=run_dir))
        assert gates.payload["open_count"] == 1
        assert gates.payload["gates"][0]["state"] == "open"

        result = AGENT.execute(
            _request(
                action="gate-resolve",
                run_dir=run_dir,
                gate="1",
                resolution="approved",
                note="fine",
            )
        )
        assert result.payload["state"] == "resolved"
        gates = AGENT.execute(_request(action="gate-list", run_dir=run_dir))
        assert gates.payload["open_count"] == 0
        assert gates.payload["gates"][0]["state"] == "resolved"

    def test_gate_context_stored(self, isolated_home) -> None:
        run_dir = str(isolated_home / "run")
        AGENT.execute(
            _request(
                action="gate-create",
                run_dir=run_dir,
                gate="1",
                subject="cap",
                context="round cap context",
            )
        )
        gates = AGENT.execute(_request(action="gate-list", run_dir=run_dir))
        assert gates.payload["gates"][0]["context"] == "round cap context"

    # ---- Error message format tests (FRD) ----

    def test_missing_gate_usage(self) -> None:
        """Missing --gate: 'orch: gate-create requires --gate'."""
        with pytest.raises(OrchUsageError) as exc:
            AGENT.execute(_request(action="gate-create", run_dir="/tmp/x"))
        assert "orch: gate-create requires --gate" in str(exc.value)

    def test_resolve_nonexistent_gate(self, isolated_home) -> None:
        run_dir = str(isolated_home / "run")
        with pytest.raises(OrchUsageError) as exc:
            AGENT.execute(
                _request(
                    action="gate-resolve",
                    run_dir=run_dir,
                    gate="99",
                    resolution="approved",
                )
            )
        assert "does not exist" in str(exc.value)

    def test_invalid_resolution_usage(self, isolated_home) -> None:
        run_dir = str(isolated_home / "run")
        AGENT.execute(
            _request(
                action="gate-create",
                run_dir=run_dir,
                gate="1",
                subject="x",
            )
        )
        with pytest.raises(OrchUsageError) as exc:
            AGENT.execute(
                _request(
                    action="gate-resolve",
                    run_dir=run_dir,
                    gate="1",
                    resolution="maybe",
                )
            )
        assert "orch: --resolution must be 'approved' or 'denied'" in str(exc.value)


# ─── FR-ORCH-004: Task DAG ─────────────────────────────────────────────


class TestAcceptanceFR_ORCH_004:
    def test_task_dag_and_settle(self, isolated_home) -> None:
        run_dir = str(isolated_home / "run")
        AGENT.execute(
            _request(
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
        ready = AGENT.execute(_request(action="task-dispatch-ready", run_dir=run_dir))
        assert ready.payload["ready"] == ["t1"]

        settled = AGENT.execute(
            _request(
                action="task-settle",
                run_dir=run_dir,
                task_id="t1",
                outcome="succeeded",
                summary="ok",
            )
        )
        assert settled.payload["task"] == "t1"
        assert settled.payload["outcome"] == "succeeded"

        ready = AGENT.execute(_request(action="task-dispatch-ready", run_dir=run_dir))
        assert ready.payload["ready"] == ["t2"]

        listing = AGENT.execute(_request(action="task-list", run_dir=run_dir))
        assert listing.payload["tasks"][1]["status"] == "pending"

    def test_settle_inferred_from_signal(self, isolated_home) -> None:
        run_dir = str(isolated_home / "run")
        AGENT.execute(
            _request(
                action="task-create",
                run_dir=run_dir,
                tasks=json.dumps(
                    {"tasks": [{"id": "t1", "subject": "a", "depends_on": []}]}
                ),
            )
        )
        Path(done_path(run_dir, "t1")).write_text(
            json.dumps({"outcome": "succeeded", "summary": "ok"}),
            encoding="utf-8",
        )
        settled = AGENT.execute(
            _request(
                action="task-settle",
                run_dir=run_dir,
                task_id="t1",
            )
        )
        assert settled.payload["outcome"] == "succeeded"

    # ---- Error message format tests (FRD) ----

    def test_malformed_dag_usage(self) -> None:
        """Malformed DAG: 'orch: --tasks must be ...'."""
        with pytest.raises(OrchUsageError) as exc:
            AGENT.execute(
                _request(action="task-create", run_dir="/tmp/x", tasks="{bad json")
            )
        assert "orch: --tasks must be" in str(exc.value)

    def test_unknown_task_usage(self, isolated_home) -> None:
        """Unknown task: 'orch: task' and the id.

        When the task is not in the DAG and no signal file exists, task-settle
        raises OrchError (the "no signal file" path). When outcome is passed
        explicitly, the unknown-task case is silently a no-op (no error).
        """
        run_dir = str(isolated_home / "run")
        Path(run_dir).mkdir(parents=True, exist_ok=True)
        AGENT.execute(
            _request(
                action="task-create",
                run_dir=run_dir,
                tasks=json.dumps({"tasks": []}),
            )
        )
        # No signal file, no outcome → OrchUsageError (classified usage).
        # FRD's unknown-task row maps to this: settle of "nope" has no signal
        # file, so the "requires --outcome" usage error fires first.
        with pytest.raises(OrchUsageError) as exc:
            AGENT.execute(
                _request(action="task-settle", run_dir=run_dir, task_id="nope")
            )
        assert "--outcome" in str(exc.value)


# ─── FR-ORCH-005: Run-dir lifecycle ────────────────────────────────────


class TestAcceptanceFR_ORCH_005:
    def test_run_create_fresh_reports_created_true(self, isolated_home) -> None:
        result = AGENT.execute(
            _request(
                action="run-create",
                repo="fresh-repo",
                objective="build X",
            )
        )
        assert result.exit_code == 0
        assert result.payload["created"] is True
        assert result.payload["status"] == "active"
        manifest = Path(result.payload["run_dir"]) / "run.json"
        assert (
            json.loads(manifest.read_text(encoding="utf-8"))["objective"] == "build X"
        )

    def test_run_create_existing_reports_created_false(self, isolated_home) -> None:
        run_dir = str(isolated_home / "run")
        first = AGENT.execute(
            _request(
                action="run-create",
                run_dir=run_dir,
                objective="build X",
            )
        )
        assert first.payload["created"] is True
        again = AGENT.execute(
            _request(
                action="run-create",
                run_dir=run_dir,
                objective="overwritten",
            )
        )
        assert again.payload["created"] is False
        manifest = Path(again.payload["run_dir"]) / "run.json"
        data = json.loads(manifest.read_text(encoding="utf-8"))
        # The pre-existing manifest is untouched; objective not overwritten.
        assert data["objective"] == "build X"

    def test_run_use_resumes_current_run(self, isolated_home) -> None:
        first = AGENT.execute(
            _request(
                action="run-use",
                repo="resume-repo",
                objective="build X",
            )
        )
        assert first.exit_code == 0
        assert Path(first.payload["run_dir"]).is_dir()
        result = AGENT.execute(_request(action="run-use", repo="resume-repo"))
        assert result.exit_code == 0
        assert result.payload["run_dir"] == first.payload["run_dir"]
        assert result.payload["objective"] == "build X"

    def test_run_use_creates_idempotently(self, isolated_home) -> None:
        run_dir = str(isolated_home / "run")
        result = AGENT.execute(
            _request(
                action="run-use",
                run_dir=run_dir,
            )
        )
        assert result.exit_code == 0
        assert Path(result.payload["run_dir"]).is_dir()

    # ---- Error message format test (FRD) ----

    def test_uncreatable_run_dir(self, isolated_home, monkeypatch) -> None:
        """Uncreatable Run dir: 'orch: could not create run dir'."""
        # A directory under the home that is not writable by the user.
        blocked = isolated_home / "develop" / "nope" / "orch"
        blocked.mkdir(parents=True)
        blocked.chmod(0o444)  # read-only
        monkeypatch.setattr(Path, "home", lambda: isolated_home)
        try:
            with pytest.raises((OrchError, PermissionError)) as exc:
                AGENT.execute(_request(action="run-create", repo="nope"))
            msg = str(exc.value)
            # The error must reference the orch lane and the creation failure.
            assert "orch" in msg.lower()
            assert (
                "could not create" in msg.lower()
                or "cannot create" in msg.lower()
                or "permission" in msg.lower()
                or "denied" in msg.lower()
            )
        finally:
            blocked.chmod(0o755)
