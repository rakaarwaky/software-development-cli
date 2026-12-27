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
from orch.src.taxonomy_orch_request import (
    ORCH_ACTION_GATE_CREATE,
    ORCH_ACTION_GATE_LIST,
    ORCH_ACTION_GATE_RESOLVE,
    ORCH_ACTION_INBOX,
    ORCH_ACTION_REPLY,
    ORCH_ACTION_RUN_CREATE,
    ORCH_ACTION_RUN_USE,
    ORCH_ACTION_SEND,
    ORCH_ACTION_TASK_CREATE,
    ORCH_ACTION_TASK_DISPATCH_READY,
    ORCH_ACTION_TASK_LIST,
    ORCH_ACTION_TASK_SETTLE,
    ORCH_ACTION_WORKER_READ,
    ORCH_ACTION_WORKER_SHOW,
    ORCH_ACTION_WORKER_START,
    ORCH_ACTION_WORKER_STOP,
    ORCH_ACTION_WORKER_TEARDOWN,
    ORCH_ACTION_WORKER_WAIT,
    ORCH_ACTIONS,
    OrchRequest,
    OrchResult,
)


class AgentOrch(IOrchAggregate):
    """Agent orchestrator for the orchestration feature.

    Routes each request to the owning capability seam by action string.
    Six injected subsystems cover the six capability families. The action
    vocabulary lives in the taxonomy layer (``ORCH_ACTIONS``) — the agent
    only routes, it never owns the list.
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
        action = request.action
        if action == ORCH_ACTION_RUN_CREATE:
            return self._run.create(request)
        if action == ORCH_ACTION_RUN_USE:
            return self._run.use(request)
        if action == ORCH_ACTION_WORKER_START:
            return self._worker.start(request)
        if action == ORCH_ACTION_WORKER_SHOW:
            return self._worker.show(request)
        if action == ORCH_ACTION_WORKER_READ:
            return self._worker.read(request)
        if action == ORCH_ACTION_WORKER_STOP:
            return self._worker.stop(request)
        if action == ORCH_ACTION_WORKER_WAIT:
            return self._wait.wait(request)
        if action == ORCH_ACTION_WORKER_TEARDOWN:
            return self._worker.teardown(request)
        if action == ORCH_ACTION_SEND:
            return self._mailbox.send(request)
        if action == ORCH_ACTION_REPLY:
            return self._mailbox.reply(request)
        if action == ORCH_ACTION_INBOX:
            return self._mailbox.inbox(request)
        if action == ORCH_ACTION_GATE_CREATE:
            return self._gate.create(request)
        if action == ORCH_ACTION_GATE_RESOLVE:
            return self._gate.resolve(request)
        if action == ORCH_ACTION_GATE_LIST:
            return self._gate.list(request)
        if action == ORCH_ACTION_TASK_CREATE:
            return self._task.create(request)
        if action == ORCH_ACTION_TASK_LIST:
            return self._task.list(request)
        if action == ORCH_ACTION_TASK_DISPATCH_READY:
            return self._task.dispatch_ready(request)
        if action == ORCH_ACTION_TASK_SETTLE:
            return self._task.settle(request)
        raise _unknown_action(action)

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
    from orch.src.utility_orch_helper import orch_usage_error

    return orch_usage_error(
        f"orch: unknown action {action!r}; expected one of {', '.join(ORCH_ACTIONS)}"
    )
