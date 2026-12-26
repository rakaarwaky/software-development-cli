"""Orch worker-lifecycle capability (AES capabilities layer).

Implements ``IOrchWorkerProtocol``: spawn a headless CLI worker bound to
a CWD, inspect it, read its log tail, fence/kill a stuck one, and tear
down every live worker in a Run.

A worker is one OS process: ``cd <cwd> && $CLI -p "<spec>"`` launched in
the background, tracked by a PID file. The spec is written to a
``<worker>.spec`` file and the worker's stdout/stderr go to
``<worker>.log``. The worker is told (in its spec) to write its
outcome to ``<worker>.done.json`` (or ``.blocked.json``) before exiting
— that is the signal contract this capability's siblings read.

Identity guard (DR-S2-009): the start time of the spawned process is
recorded next to its PID; ``stop``/``teardown`` verify the recorded PID
still names that process before sending SIGTERM, so a reused PID is
never signalled.
"""

from __future__ import annotations

import os
import subprocess
import time
from pathlib import Path

from orch.src.contract_orch_protocol import IOrchWorkerProtocol
from orch.src.taxonomy_orch_request import OrchRequest, OrchResult
from orch.src.utility_orch_helper import (
    drop_pid,
    materialize_run_dir,
    orch_runtime_error,
    pid_alive,
    pid_identity_verified,
    read_pid,
    read_signal,
    read_worker_log_tail,
    resolve_run_dir,
    safe_token,
    settle_workers,
    write_pid,
    write_spec,
)

# ─── Block 1: Module Declaration ───────────────────────────────────────


class CapabilitiesOrchWorker(IOrchWorkerProtocol):
    """Headless CLI worker lifecycle capability."""

    def __init__(self) -> None:
        pass

    # ─── Block 2: Module Contract ──────────────────────────────────────

    def start(self, request: OrchRequest) -> OrchResult:
        run_dir = materialize_run_dir(request.run_dir, request.repo)
        if not request.worker:
            raise _usage("orch: worker-start requires --worker <name>")
        worker = safe_token(request.worker, "worker")
        if not request.cli:
            raise _usage("orch: worker-start requires --cli <command>")
        spec = _build_spec(request, run_dir)
        write_spec(run_dir, worker, spec, request.cwd)
        log = Path(run_dir) / f"{worker}.log"
        try:
            with log.open("ab") as handle:
                proc = subprocess.Popen(
                    _launch_argv(request),
                    shell=False,
                    cwd=request.cwd or None,
                    stdout=handle,
                    stderr=subprocess.STDOUT,
                    start_new_session=True,
                    stdin=subprocess.DEVNULL,
                )
        except OSError as exc:
            raise orch_runtime_error(f"orch: could not launch worker {worker!r}: {exc}")
        write_pid(run_dir, worker, proc.pid, started_at=time.time())
        return OrchResult(
            payload={
                "worker": worker,
                "pid": proc.pid,
                "run_dir": run_dir,
                "log": str(log),
                "cwd": request.cwd or "",
            },
            exit_code=0,
        )

    def show(self, request: OrchRequest) -> OrchResult:
        run_dir = resolve_run_dir(request.run_dir, request.repo)
        if not request.worker:
            raise _usage("orch: worker-show requires --worker <name>")
        worker = safe_token(request.worker, "worker")
        pid = read_pid(run_dir, worker)
        signal = read_signal(run_dir, worker)
        cwd = ""
        cwd_file = Path(run_dir) / f"{worker}.cwd"
        if cwd_file.exists():
            cwd = cwd_file.read_text(encoding="utf-8").strip()
        state = "live" if pid_alive(pid) else "settled"
        if signal["state"] == "blocked":
            state = "blocked"
        return OrchResult(
            payload={
                "worker": worker,
                "pid": pid,
                "alive": pid_alive(pid),
                "state": state,
                "signal": signal,
                "cwd": cwd,
            },
            exit_code=0,
        )

    def read(self, request: OrchRequest) -> OrchResult:
        run_dir = resolve_run_dir(request.run_dir, request.repo)
        if not request.worker:
            raise _usage("orch: worker-read requires --worker <name>")
        worker = safe_token(request.worker, "worker")
        lines = request.tail_lines if request.tail_lines > 0 else 50
        return OrchResult(
            payload={
                "worker": worker,
                "lines": read_worker_log_tail(run_dir, worker, lines),
                "tail": lines,
            },
            exit_code=0,
        )

    def stop(self, request: OrchRequest) -> OrchResult:
        run_dir = materialize_run_dir(request.run_dir, request.repo)
        if not request.worker:
            raise _usage("orch: worker-stop requires --worker <name>")
        worker = safe_token(request.worker, "worker")
        pid = read_pid(run_dir, worker)
        killed = False
        reused = False
        confirmed_dead = False
        if pid_alive(pid):
            # DR-S2-009: verify the PID still names the recorded worker
            # before signalling it.
            if pid_identity_verified(run_dir, worker, pid):
                try:
                    os.kill(pid, 15)  # SIGTERM
                    killed = True
                except OSError:
                    pass  # keep the PID file so the live worker stays trackable
            else:
                reused = True
            if killed:
                confirmed_dead = True
                drop_pid(run_dir, worker)
        else:
            confirmed_dead = True
            drop_pid(run_dir, worker)
        payload: dict = {"worker": worker, "killed": killed, "pid": pid}
        if reused:
            payload["pid_reused"] = True
        return OrchResult(payload=payload, exit_code=0)

    def teardown(self, request: OrchRequest) -> OrchResult:
        run_dir = materialize_run_dir(request.run_dir, request.repo)
        report = settle_workers(run_dir)
        return OrchResult(payload=report, exit_code=0)

    # ─── Block 3: Module Helpers ───────────────────────────────────────

    def __repr__(self) -> str:
        return "CapabilitiesOrchWorker()"


def _launch_argv(request: OrchRequest) -> list[str]:
    """Build the worker argv: ``$CLI [-p] [--no-session] -- <spec>``.

    The spec is passed as a single argument after the CLI's own flags.
    ``--extra-args`` (space-separated) is inserted before the spec for
    CLIs that need a provider/model override.
    """
    argv = [request.cli]
    extra = request.extra_args.strip()
    if request.no_session:
        argv.append("--no-session")
    if request.model:
        argv.extend(["--model", request.model])
    if extra:
        argv.extend(extra.split())
    argv.extend(["-p", request.spec])
    return argv


def _build_spec(request: OrchRequest, run_dir: str) -> str:
    """Return the spec text with the Run-dir signal contract appended.

    The coordinator inlines the absolute Run dir into the spec so the
    worker (a separate process) knows where to write its outcome.
    """
    worker = request.worker
    base = request.spec or ""
    if not base:
        raise _usage("orch: worker-start requires --spec <text>")
    contract = (
        "\n\nWhen done, write this file (and ONLY this file, plus any artifacts the "
        "spec names):\n"
        f'  "{run_dir}/{worker}.done.json"  ->  '
        '{"outcome": "succeeded"|"failed", "summary": "<one-line>"}\n'
        "On a blocker:\n"
        f'  "{run_dir}/{worker}.blocked.json"  ->  '
        '{"message": "<what is blocked>"}\n'
        "Then exit.\n"
    )
    return base + contract


def _usage(message: str) -> Exception:
    """Build the classified usage error for this capability."""
    from orch.src.utility_orch_helper import orch_usage_error

    return orch_usage_error(message)
