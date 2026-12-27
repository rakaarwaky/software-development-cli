"""Tests for CapabilitiesOrchStore's run-dir + worker signal helpers.

Covers:
- resolve_run_dir / ensure_run_dir create the manifest idempotently
- PID write/read/drop round-trip
- .done.json / .blocked.json signal reads
- mailbox send/read round-trip, worker_done body validation
- gate create/resolve/list states
- task DAG ready / settle logic
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from orch.src.utility_orch_helper import (
    default_run_dir,
    ensure_run_dir,
    gate_paths,
    inbox_path,
    list_gates,
    materialize_run_dir,
    read_inbox,
    read_pid,
    read_signal,
    read_tasks,
    ready_tasks,
    resolve_run_dir,
    safe_token,
    send_message,
    task_status,
    write_json_file,
    write_pid,
)
from shared.src.taxonomy_sdc_error import OrchError, OrchUsageError

# ─── Run dir ─────────────────────────────────────────────────────────


class TestRunDir:
    def test_default_run_dir_uses_develop_root(self, isolated_home):
        d = default_run_dir("my-repo")
        assert d == str(isolated_home / "develop" / "my-repo" / "orch" / "current")

    def test_ensure_creates_manifest(self, isolated_home):
        d = default_run_dir("my-repo")
        path = ensure_run_dir(d, "objective X")
        manifest = path / "run.json"
        assert manifest.is_file()
        data = json.loads(manifest.read_text(encoding="utf-8"))
        assert data["objective"] == "objective X"
        assert data["status"] == "active"

    def test_ensure_is_idempotent(self, isolated_home):
        d = default_run_dir("my-repo")
        ensure_run_dir(d, "first")
        ensure_run_dir(d, "second")
        data = json.loads((Path(d) / "run.json").read_text(encoding="utf-8"))
        assert data["objective"] == "first"  # not overwritten

    def test_resolve_explicit_wins(self, isolated_home):
        d = str(isolated_home / "custom" / "run")
        resolved = resolve_run_dir(d, "my-repo")
        assert resolved == d
        # DR-S2-018: resolve is pure — it must NOT materialise a phantom Run.
        assert not (Path(resolved) / "run.json").exists()
        materialised = materialize_run_dir(d, "my-repo", "objective X")
        assert (Path(materialised) / "run.json").is_file()

    def test_resolve_repo_without_cwd(self, isolated_home, monkeypatch):
        monkeypatch.chdir(isolated_home)
        d = resolve_run_dir("", "my-repo")
        assert d == str(isolated_home / "develop" / "my-repo" / "orch" / "current")
        assert not (Path(d) / "run.json").exists()

    def test_materialize_creates_and_does_not_overwrite(self, isolated_home):
        d = materialize_run_dir("", "my-repo", "first")
        assert (Path(d) / "run.json").is_file()
        ensure_run_dir(d, "second")
        data = json.loads((Path(d) / "run.json").read_text(encoding="utf-8"))
        assert data["objective"] == "first"


# ─── PID ─────────────────────────────────────────────────────────────


class TestPid:
    def test_round_trip(self, isolated_home):
        d = materialize_run_dir("", "r")
        write_pid(d, "w1", 12345)
        assert read_pid(d, "w1") == 12345

    def test_missing_pid_returns_none(self, isolated_home):
        d = materialize_run_dir("", "r")
        assert read_pid(d, "w1") is None

    def test_stale_pid_returns_none(self, isolated_home):
        d = materialize_run_dir("", "r")
        from orch.src.utility_orch_helper import pid_path

        pid_path(d, "w1").write_text("not-a-number", encoding="utf-8")
        assert read_pid(d, "w1") is None


# ─── Worker signals ──────────────────────────────────────────────────


class TestWorkerSignals:
    def test_running_when_no_signal(self, isolated_home):
        d = materialize_run_dir("", "r")
        assert read_signal(d, "w1")["state"] == "running"

    def test_settled_from_done(self, isolated_home):
        d = materialize_run_dir("", "r")
        write_json_file(
            Path(d) / "w1.done.json", {"outcome": "succeeded", "summary": "ok"}
        )
        signal = read_signal(d, "w1")
        assert signal["state"] == "settled"
        assert signal["outcome"] == "succeeded"

    def test_blocked_from_blocked_file(self, isolated_home):
        d = materialize_run_dir("", "r")
        write_json_file(Path(d) / "w1.blocked.json", {"message": "need creds"})
        signal = read_signal(d, "w1")
        assert signal["state"] == "blocked"
        assert signal["message"] == "need creds"

    def test_malformed_done_raises(self, isolated_home):
        d = materialize_run_dir("", "r")
        (Path(d) / "w1.done.json").write_text("{not json", encoding="utf-8")
        with pytest.raises(OrchError):
            read_signal(d, "w1")


# ─── Mailbox ─────────────────────────────────────────────────────────


class TestMailbox:
    def test_send_appends_to_recipient_inbox(self, isolated_home):
        d = materialize_run_dir("", "r")
        record = send_message(
            d, to="coordinator", from_agent="worker-1", mtype="worker_done", body="done"
        )
        assert record["to"] == "coordinator"
        assert record["from"] == "worker-1"
        msgs = read_inbox(d, "coordinator")
        assert len(msgs) == 1
        assert msgs[0]["body"] == "done"
        # recipient inbox file exists under inbox/
        assert inbox_path(d, "coordinator").is_file()

    def test_send_to_invalid_agent_raises(self, isolated_home):
        d = materialize_run_dir("", "r")
        with pytest.raises(OrchError):
            send_message(d, to="a/b", from_agent="x", mtype="report", body="b")

    def test_worker_done_empty_body_raises(self, isolated_home):
        d = materialize_run_dir("", "r")
        # DR-S2-013: an empty worker_done body is a usage error.
        with pytest.raises(OrchUsageError):
            send_message(
                d, to="coordinator", from_agent="w", mtype="worker_done", body="   "
            )

    def test_inbox_empty_when_absent(self, isolated_home):
        d = materialize_run_dir("", "r")
        assert read_inbox(d, "nobody") == []

    def test_two_way_round_trip(self, isolated_home):
        d = materialize_run_dir("", "r")
        send_message(
            d,
            to="coordinator",
            from_agent="worker-1",
            mtype="worker_done",
            body="finished",
        )
        send_message(
            d,
            to="worker-1",
            from_agent="coordinator",
            mtype="reply",
            body="good, next task",
        )
        assert len(read_inbox(d, "worker-1")) == 1
        assert read_inbox(d, "worker-1")[0]["type"] == "reply"


# ─── Gates ───────────────────────────────────────────────────────────


class TestGates:
    def test_gate_paths(self, isolated_home):
        d = materialize_run_dir("", "r")
        paths = gate_paths(d, "1")
        assert paths["subject"].name == "gate-1.subject"
        assert paths["resolution"].name == "gate-1.resolution"

    def test_gate_list_open_then_resolved(self, isolated_home):
        d = materialize_run_dir("", "r")
        paths = gate_paths(d, "1")
        paths["subject"].write_text("Round cap reached", encoding="utf-8")
        gates = list_gates(d)
        assert len(gates) == 1
        assert gates[0]["state"] == "open"
        assert gates[0]["subject"] == "Round cap reached"
        paths["resolution"].write_text("approved", encoding="utf-8")
        gates = list_gates(d)
        assert gates[0]["state"] == "resolved"


# ─── Task DAG ────────────────────────────────────────────────────────


class TestTaskDag:
    def _write_tasks(self, d: str, tasks: list) -> None:
        write_json_file(Path(d) / "tasks.json", {"tasks": tasks})

    def test_ready_requires_dep_succeeded(self, isolated_home):
        d = materialize_run_dir("", "r")
        self._write_tasks(
            d,
            [
                {"id": "t1", "subject": "a", "depends_on": []},
                {"id": "t2", "subject": "b", "depends_on": ["t1"]},
            ],
        )
        assert ready_tasks(d) == ["t1"]
        # settle t1: worker done-signal + recorded status -> t2 becomes ready
        write_json_file(
            Path(d) / "t1.done.json", {"outcome": "succeeded", "summary": "ok"}
        )
        doc = read_tasks(d)
        for t in doc["tasks"]:
            if t["id"] == "t1":
                t["status"] = "succeeded"
        write_json_file(Path(d) / "tasks.json", doc)
        assert ready_tasks(d) == ["t2"]

    def test_task_status_settled_from_worker_done(self, isolated_home):
        d = materialize_run_dir("", "r")
        self._write_tasks(d, [{"id": "t1", "subject": "a", "depends_on": []}])
        write_json_file(
            Path(d) / "t1.done.json", {"outcome": "succeeded", "summary": "ok"}
        )
        assert task_status(d, "t1") == "succeeded"

    def test_task_status_pending(self, isolated_home):
        d = materialize_run_dir("", "r")
        self._write_tasks(d, [{"id": "t1", "subject": "a", "depends_on": []}])
        assert task_status(d, "t1") == "pending"

    def test_unknown_task_raises(self, isolated_home):
        d = materialize_run_dir("", "r")
        self._write_tasks(d, [])
        with pytest.raises(OrchError):
            task_status(d, "nope")

    def test_ready_dangling_dep_blocks(self, isolated_home):
        # DR-S1-001: a dependency id not in the DAG must BLOCK the
        # dependent task instead of silently ignoring it.
        d = materialize_run_dir("", "r")
        self._write_tasks(
            d,
            [
                {"id": "t1", "subject": "a", "depends_on": []},
                {"id": "t2", "subject": "b", "depends_on": ["ghost"]},
            ],
        )
        assert ready_tasks(d) == ["t1"]
        assert "t2" not in ready_tasks(d)

    def test_ready_dep_failed_blocks(self, isolated_home):
        # a task whose dependency settled 'failed' is not ready
        d = materialize_run_dir("", "r")
        self._write_tasks(
            d,
            [
                {"id": "t1", "subject": "a", "depends_on": []},
                {"id": "t2", "subject": "b", "depends_on": ["t1"]},
            ],
        )
        write_json_file(
            Path(d) / "t1.done.json", {"outcome": "failed", "summary": "boom"}
        )
        assert ready_tasks(d) == []

    def test_ready_task_without_status_runs_immediately(self, isolated_home):
        # a root task with no status is ready even with no worker signal
        d = materialize_run_dir("", "r")
        self._write_tasks(d, [{"id": "root", "subject": "r", "depends_on": []}])
        assert ready_tasks(d) == ["root"]


# ─── Token validation ────────────────────────────────────────────────


class TestToken:
    def test_safe_token_accepts_normal_names(self):
        assert safe_token("worker-1", "worker") == "worker-1"
        assert safe_token("coordinator", "agent") == "coordinator"

    def test_safe_token_rejects_empty(self):
        with pytest.raises(OrchError):
            safe_token("", "gate")

    def test_safe_token_rejects_path_traversal(self):
        with pytest.raises(OrchError):
            safe_token("../etc/passwd", "worker")

    def test_safe_token_rejects_space(self):
        with pytest.raises(OrchError):
            safe_token("a b", "worker")
