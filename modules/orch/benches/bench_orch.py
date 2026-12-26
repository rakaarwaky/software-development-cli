"""Benchmark suite for the orch Run-dir hot paths.

Flat bench files live in ``benches/`` — the prefix ``bench_`` is the
virtual folder. Benchmarks target the FRD p95 latencies:

- inbox read: < 50ms
- gate list:  < 20ms
- DAG settle: < 20ms

Use ``pytest --benchmark-only`` (or run the file directly) to measure.
"""

from __future__ import annotations

import json
import time
from pathlib import Path

import pytest

from orch.src.utility_orch_helper import (
    default_run_dir,
    ensure_run_dir,
    gate_paths,
    inbox_path,
    list_gates,
    read_inbox,
    read_pid,
    read_signal,
    read_tasks,
    ready_tasks,
    resolve_run_dir,
    send_message,
    task_status,
    write_json_file,
    write_pid,
)


def _make_run_dir(tmp_path: Path, objective: str = "bench") -> Path:
    """Create a fresh Run dir + manifest under the tmp home."""
    d = tmp_path / "develop" / "bench-repo" / "orch" / "current"
    return ensure_run_dir(str(d), objective)


# ─── Inbox read ────────────────────────────────────────────────────────


def bench_inbox_read(benchmark, tmp_path, monkeypatch) -> None:
    """Read a coordinator inbox with 200 messages. Target < 50ms."""
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    d = _make_run_dir(tmp_path)
    for i in range(200):
        send_message(
            str(d),
            to="coordinator",
            from_agent="worker-1",
            mtype="worker_done",
            body=f"msg {i}",
        )

    result = benchmark(read_inbox, str(d), "coordinator")
    assert len(result) == 200


# ─── Gate list ─────────────────────────────────────────────────────────


def bench_gate_list(benchmark, tmp_path, monkeypatch) -> None:
    """List 50 gates. Target < 20ms."""
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    d = _make_run_dir(tmp_path)
    for i in range(1, 51):
        paths = gate_paths(str(d), str(i))
        paths["subject"].write_text(f"gate {i}", encoding="utf-8")
        if i % 2 == 0:
            paths["resolution"].write_text("approved", encoding="utf-8")

    result = benchmark(list_gates, str(d))
    assert len(result) == 50


# ─── Task DAG ready ───────────────────────────────────────────────────


def bench_task_dag_ready(benchmark, tmp_path, monkeypatch) -> None:
    """Compute ready tasks over a 100-node chain. Target < 20ms."""
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    d = _make_run_dir(tmp_path)
    tasks = []
    for i in range(100):
        deps = [f"t{i}"] if i > 0 else []
        tasks.append({"id": f"t{i + 1}", "subject": f"task {i}", "depends_on": deps})
    write_json_file(Path(d) / "tasks.json", {"tasks": tasks})
    # Pre-settle all except the last two so the chain has a frontier.
    for i in range(1, 99):
        write_json_file(Path(d) / f"t{i}.done.json", {"outcome": "succeeded", "summary": "ok"})

    result = benchmark(ready_tasks, str(d))
    assert len(result) >= 1


def bench_task_status(benchmark, tmp_path, monkeypatch) -> None:
    """Single task_status over a 100-node DAG with a settled worker signal."""
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    d = _make_run_dir(tmp_path)
    tasks = [
        {"id": "t1", "subject": "a", "depends_on": []},
        {"id": "t2", "subject": "b", "depends_on": ["t1"]},
    ]
    write_json_file(Path(d) / "tasks.json", {"tasks": tasks})
    write_json_file(Path(d) / "t1.done.json", {"outcome": "succeeded", "summary": "ok"})

    result = benchmark(task_status, str(d), "t1")
    assert result == "succeeded"


# ─── Worker signal read ────────────────────────────────────────────────


def bench_read_signal(benchmark, tmp_path, monkeypatch) -> None:
    """Read a settled worker signal. Baseline for worker-wait polling."""
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    d = _make_run_dir(tmp_path)
    write_json_file(Path(d) / "w1.done.json", {"outcome": "succeeded", "summary": "ok"})
    write_pid(str(d), "w1", 1)

    result = benchmark(read_signal, str(d), "w1")
    assert result["state"] == "settled"


# ─── PID read ──────────────────────────────────────────────────────────


def bench_read_pid(benchmark, tmp_path, monkeypatch) -> None:
    """Round-trip PID read over a 1000-worker Run dir."""
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    d = _make_run_dir(tmp_path)
    for i in range(1000):
        write_pid(str(d), f"w{i}", i + 1)

    result = benchmark(read_pid, str(d), "w999")
    assert result == 1000


if __name__ == "__main__":
    # Standalone benchmark runner (no pytest-benchmark required).
    import tempfile
    import unittest.mock

    def _run_bench(fn):
        # Build a minimal fake monkeypatch object (bench functions call
        # ``monkeypatch.setattr`` which is a no-op for our fake).
        monkeypatch = unittest.mock.MagicMock()
        monkeypatch.setattr = lambda *a, **kw: None
        tmp_path = Path(tempfile.mkdtemp())

        def _fake_benchmark(func, *args, **kw):
            """Stand-in for pytest-benchmark's ``benchmark`` callable."""
            return func(*args, **kw)

        # The bench functions take (benchmark, tmp_path, monkeypatch).
        fn(_fake_benchmark, tmp_path, monkeypatch)
        print(f"{fn.__name__}: OK")

    for _b in (
        bench_inbox_read,
        bench_gate_list,
        bench_task_dag_ready,
        bench_task_status,
        bench_read_signal,
        bench_read_pid,
    ):
        _run_bench(_b)
