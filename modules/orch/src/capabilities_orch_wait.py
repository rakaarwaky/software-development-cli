"""Orch poll-and-wait capability (AES capabilities layer).

Implements ``IOrchWaitProtocol``: bounded blocking wait on a worker's
settlement. A worker is settled when its ``.done.json`` or
``.blocked.json`` file appears or its process exits.

The wait is *foreground-bounded*: the caller passes a timeout in
seconds and the capability polls (with an interval) until either the
signal appears or the deadline elapses. This matches the lane's
"stay under the host tool's foreground cap" guidance — a long wait
should be re-issued by the caller, not done in one unbounded call.
"""

from __future__ import annotations

import time

from orch.src.contract_orch_protocol import IOrchWaitProtocol
from orch.src.taxonomy_orch_request import OrchRequest, OrchResult
from orch.src.utility_orch_helper import (
    pid_alive,
    read_pid,
    read_signal,
    resolve_run_dir,
)

# ─── Block 1: Module Declaration ──────────────────────────────────────


class CapabilitiesOrchWait(IOrchWaitProtocol):
    """Poll-and-wait capability over the worker signal files."""

    def __init__(self) -> None:
        pass

    # ─── Block 2: Module Contract ──────────────────────────────────────

    def wait(self, request: OrchRequest) -> OrchResult:
        run_dir = resolve_run_dir(request.run_dir, request.repo)
        worker = request.worker
        if not worker:
            raise _usage("orch: worker-wait requires --worker <name>")
        timeout_s = request.timeout_s if request.timeout_s > 0 else 300
        poll_s = request.poll_s if request.poll_s > 0 else 10

        deadline = time.monotonic() + timeout_s
        last_signal = read_signal(run_dir, worker)
        while True:
            signal = read_signal(run_dir, worker)
            if signal["state"] != "running":
                last_signal = signal
                break
            pid = read_pid(run_dir, worker)
            if not pid_alive(pid):
                # Process gone: settle from whatever signal files exist.
                last_signal = read_signal(run_dir, worker)
                break
            if time.monotonic() >= deadline:
                break
            time.sleep(min(poll_s, max(0.1, deadline - time.monotonic())))
            last_signal = read_signal(run_dir, worker)

        outcome = last_signal.get("state", "running")
        # DR-S2-007: a dead PID with no signal file is an explicit
        # "exited" (not "timed_out") so a coordinator can settle the
        # task as failed rather than re-waiting forever on a dead worker.
        crashed = outcome == "running" and not pid_alive(read_pid(run_dir, worker))
        timed_out = outcome == "running" and not crashed
        return OrchResult(
            payload={
                "worker": worker,
                "state": "exited" if crashed else outcome,
                "timed_out": timed_out,
                "crashed": crashed,
                "outcome": last_signal.get("outcome", ""),
                "summary": last_signal.get("summary", ""),
                "message": last_signal.get("message", ""),
            },
            exit_code=0,
        )

    # ─── Block 3: Module Helpers ───────────────────────────────────────

    def __repr__(self) -> str:
        return "CapabilitiesOrchWait()"


def _usage(message: str) -> Exception:
    from shared.src.taxonomy_sdc_error import OrchUsageError

    return OrchUsageError(message)
