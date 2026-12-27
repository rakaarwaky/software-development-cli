"""Orch-domain capability contracts (AES contract layer, ABC).

Six capability seams for the file-based orchestration lane:

  IOrchRunProtocol     — Run-dir create / use
  IOrchWorkerProtocol  — spawn/inspect/settle headless CLI workers
  IOrchWaitProtocol    — poll-and-wait + signal-file reads
  IOrchMailboxProtocol — two-way send / inbox / reply messages
  IOrchGateProtocol    — decision gate create / resolve / list
  IOrchTaskProtocol    — task DAG create / list / dispatch-ready / settle

The agent orchestrator dispatches ``OrchRequest`` across these seams by
the request's ``action`` string; the surface calls the agent's aggregate
``execute`` and renders the resulting ``OrchResult`` payload as JSON.
"""

from __future__ import annotations

from abc import ABC, abstractmethod

from orch.src.taxonomy_orch_request import OrchRequest, OrchResult


class IOrchWorkerProtocol(ABC):
    """Headless CLI worker lifecycle capability seam."""

    @abstractmethod
    def start(self, request: OrchRequest) -> OrchResult:
        """Launch a background worker; record its PID, log, and spec."""
        ...

    @abstractmethod
    def show(self, request: OrchRequest) -> OrchResult:
        """Inspect one worker: alive? state? last signal files?"""
        ...

    @abstractmethod
    def read(self, request: OrchRequest) -> OrchResult:
        """Return the last ``tail_lines`` of the worker's log."""
        ...

    @abstractmethod
    def stop(self, request: OrchRequest) -> OrchResult:
        """Fence and kill a stuck worker; drop its PID file."""
        ...

    @abstractmethod
    def teardown(self, request: OrchRequest) -> OrchResult:
        """Settle every live worker in the Run (idempotent)."""
        ...


class IOrchWaitProtocol(ABC):
    """Poll-and-wait and signal-file capability seam."""

    @abstractmethod
    def wait(self, request: OrchRequest) -> OrchResult:
        """Block (bounded) until the worker settles or the timeout elapses."""
        ...


class IOrchMailboxProtocol(ABC):
    """Two-way message capability seam (send / inbox / reply)."""

    @abstractmethod
    def send(self, request: OrchRequest) -> OrchResult:
        """Append a message to the recipient's inbox file."""
        ...

    @abstractmethod
    def reply(self, request: OrchRequest) -> OrchResult:
        """Append a reply to the original sender's inbox file."""
        ...

    @abstractmethod
    def inbox(self, request: OrchRequest) -> OrchResult:
        """List messages in one agent's inbox (JSONL)."""
        ...


class IOrchGateProtocol(ABC):
    """Decision-gate capability seam (create / resolve / list)."""

    @abstractmethod
    def create(self, request: OrchRequest) -> OrchResult:
        """Create an open gate with a subject and context."""
        ...

    @abstractmethod
    def resolve(self, request: OrchRequest) -> OrchResult:
        """Resolve a gate (approved/denied + note)."""
        ...

    @abstractmethod
    def list(self, request: OrchRequest) -> OrchResult:
        """List every gate, resolved and open."""
        ...


class IOrchTaskProtocol(ABC):
    """Task DAG capability seam (create / list / dispatch-ready / settle)."""

    @abstractmethod
    def create(self, request: OrchRequest) -> OrchResult:
        """Write the task DAG JSON into the Run dir."""
        ...

    @abstractmethod
    def list(self, request: OrchRequest) -> OrchResult:
        """Return the task DAG with per-task status."""
        ...

    @abstractmethod
    def dispatch_ready(self, request: OrchRequest) -> OrchResult:
        """List tasks whose deps are all settled with outcome=succeeded."""
        ...

    @abstractmethod
    def settle(self, request: OrchRequest) -> OrchResult:
        """Mark one task settled with its outcome (from a worker's .done.json)."""
        ...


class IOrchRunProtocol(ABC):
    """Run-directory lifecycle capability seam (run-create / run-use)."""

    @abstractmethod
    def create(self, request: OrchRequest) -> OrchResult:
        """Create a fresh Run directory with its manifest."""
        ...

    @abstractmethod
    def use(self, request: OrchRequest) -> OrchResult:
        """Resume coordinating the Run the caller is bound to (or current)."""
        ...
