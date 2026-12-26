"""Orch agent orchestrator (AES agent layer).

Routes an ``OrchRequest`` to the correct capability seam by action. The
agent is pure dispatch — no I/O, no computation, no local state.
"""

from __future__ import annotations

from orch.src.contract_orch_aggregate import IOrchAggregate
from orch.src.contract_orch_protocol import (
    IOrchGateProtocol,
    IOrchMailboxProtocol,
    IOrchRunProtocol,
    IOrchTaskProtocol,
    IOrchWaitProtocol,
    IOrchWorkerProtocol,
)
from orch.src.taxonomy_orch_request import OrchRequest, OrchResult

_RUN_CREATE = "run-create"
_RUN_USE = "run-use"
_WORKER_START = "worker-start"
_WORKER_SHOW = "worker-show"
_WORKER_READ = "worker-read"
_WORKER_STOP = "worker-stop"
_WORKER_WAIT = "worker-wait"
_WORKER_TEARDOWN = "worker-teardown"
_SEND = "send"
_REPLY = "reply"
_INBOX = "inbox"
_GATE_CREATE = "gate-create"
_GATE_RESOLVE = "gate-resolve"
_GATE_LIST = "gate-list"
_TASK_CREATE = "task-create"
_TASK_LIST = "task-list"
_TASK_DISPATCH_READY = "task-dispatch-ready"
_TASK_SETTLE = "task-settle"

# ─── Block 1: Module Declaration ──────────────────────────────────────

class AgentOrch(IOrchAggregate):
    """Agent orchestrator for the orchestration feature.

    Routes each request to the owning capability seam by action string.
    Six injected subsystems cover the six capability families.
    """

    def __init__(
        self,
        run_cap: IOrchRunProtocol,
        worker_cap: IOrchWorkerProtocol,
        wait_cap: IOrchWaitProtocol,
        mailbox_cap: IOrchMailboxProtocol,
        gate_cap: IOrchGateProtocol,
        task_cap: IOrchTaskProtocol,
    ) -> None:
        self._run = run_cap
        self._worker = worker_cap
        self._wait = wait_cap
        self._mailbox = mailbox_cap
        self._gate = gate_cap
        self._task = task_cap

    # ─── Block 2: Module Contract ──────────────────────────────────────

    def execute(self, request: OrchRequest) -> OrchResult:
        if request.action == _RUN_CREATE:
            return self._run.create(request)
        if request.action == _RUN_USE:
            return self._run.use(request)
        if request.action == _WORKER_START:
            return self._worker.start(request)
        if request.action == _WORKER_SHOW:
            return self._worker.show(request)
        if request.action == _WORKER_READ:
            return self._worker.read(request)
        if request.action == _WORKER_STOP:
            return self._worker.stop(request)
        if request.action == _WORKER_WAIT:
            return self._wait.wait(request)
        if request.action == _WORKER_TEARDOWN:
            return self._worker.teardown(request)
        if request.action == _SEND:
            return self._mailbox.send(request)
        if request.action == _REPLY:
            return self._mailbox.reply(request)
        if request.action == _INBOX:
            return self._mailbox.inbox(request)
        if request.action == _GATE_CREATE:
            return self._gate.create(request)
        if request.action == _GATE_RESOLVE:
            return self._gate.resolve(request)
        if request.action == _GATE_LIST:
            return self._gate.list(request)
        if request.action == _TASK_CREATE:
            return self._task.create(request)
        if request.action == _TASK_LIST:
            return self._task.list(request)
        if request.action == _TASK_DISPATCH_READY:
            return self._task.dispatch_ready(request)
        if request.action == _TASK_SETTLE:
            return self._task.settle(request)
        raise _unknown_action(request.action)

    # ─── Block 3: Module Helpers ───────────────────────────────────────

    @classmethod
    def create(
        cls,
        run_cap: IOrchRunProtocol,
        worker_cap: IOrchWorkerProtocol,
        wait_cap: IOrchWaitProtocol,
        mailbox_cap: IOrchMailboxProtocol,
        gate_cap: IOrchGateProtocol,
        task_cap: IOrchTaskProtocol,
    ) -> AgentOrch:
        return cls(
            run_cap=run_cap,
            worker_cap=worker_cap,
            wait_cap=wait_cap,
            mailbox_cap=mailbox_cap,
            gate_cap=gate_cap,
            task_cap=task_cap,
        )

    def __repr__(self) -> str:
        return "AgentOrch()"


def _unknown_action(action: str) -> Exception:
    from shared.src.taxonomy_sdc_error import OrchUsageError

    return OrchUsageError(
        f"orch: unknown action {action!r}; expected one of run-create, run-use, "
        f"worker-start, worker-show, worker-read, worker-stop, worker-wait, "
        f"worker-teardown, send, reply, inbox, gate-create, gate-resolve, "
        f"gate-list, task-create, task-list, task-dispatch-ready, task-settle"
    )
