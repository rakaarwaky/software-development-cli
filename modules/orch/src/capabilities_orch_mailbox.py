"""Orch two-way mailbox capability (AES capabilities layer).

Implements ``IOrchMailboxProtocol``: the file-based two-way messaging
lane. ``send`` appends a message to the recipient's inbox JSONL file;
``inbox`` lists one agent's mailbox; ``reply`` is a convenience send
back to the original sender's inbox.

This is the "worker sends a report back to the coordinator" primitive:
a worker (or the coordinator) that finishes a task calls
``sdc orch send --to <coordinator> --type worker_done --body "<report>"``,
which lands in the coordinator's inbox; the coordinator reads it with
``sdc orch inbox --as <coordinator>`` and answers with
``sdc orch reply --to <worker> --body "<instruction>"`` (or spawns a
fresh worker — this lane has no persistent dispatch handle, so a
follow-up task is a new worker, not a live-session handoff).
"""

from __future__ import annotations

import json

from orch.src.contract_orch_protocol import IOrchMailboxProtocol
from orch.src.taxonomy_orch_request import OrchRequest, OrchResult
from orch.src.utility_orch_helper import (
    ORCH_MSG_REPLY,
    ORCH_MSG_REPORT,
    inbox_path,
    read_inbox,
    resolve_run_dir,
    send_message,
)

# ─── Block 1: Module Declaration ──────────────────────────────────────


class CapabilitiesOrchMailbox(IOrchMailboxProtocol):
    """Two-way file-based messaging capability."""

    def __init__(self) -> None:
        pass

    # ─── Block 2: Module Contract ──────────────────────────────────────

    def send(self, request: OrchRequest) -> OrchResult:
        run_dir = resolve_run_dir(request.run_dir, request.repo)
        payload = _parse_payload(request.payload)
        record = send_message(
            run_dir,
            to=request.to,
            from_agent=request.from_agent or "coordinator",
            mtype=request.mtype or ORCH_MSG_REPORT,
            body=request.body,
            payload=payload,
        )
        return OrchResult(
            payload={
                "sent": record,
                "inbox": str(inbox_path(run_dir, request.to)),
            },
            exit_code=0,
        )

    def reply(self, request: OrchRequest) -> OrchResult:
        """Reply to the most recent inbound message (or to a named sender)."""
        run_dir = resolve_run_dir(request.run_dir, request.repo)
        sender = request.to if request.to else request.from_agent
        if not sender:
            raise _usage("orch: reply requires --to <sender>")
        record = send_message(
            run_dir,
            to=sender,
            from_agent=request.from_agent or "coordinator",
            mtype=request.mtype or ORCH_MSG_REPLY,
            body=request.body,
            payload=_parse_payload(request.payload),
        )
        return OrchResult(
            payload={"replied": record, "to": sender},
            exit_code=0,
        )

    def inbox(self, request: OrchRequest) -> OrchResult:
        run_dir = resolve_run_dir(request.run_dir, request.repo)
        agent = request.from_agent if request.from_agent else "coordinator"
        records = read_inbox(run_dir, agent)
        unread = [r for r in records if not r.get("read")]
        return OrchResult(
            payload={
                "agent": agent,
                "count": len(records),
                "unread": len(unread),
                "messages": records,
            },
            exit_code=0,
        )

    # ─── Block 3: Module Helpers ───────────────────────────────────────

    def __repr__(self) -> str:
        return "CapabilitiesOrchMailbox()"


def _parse_payload(raw: str) -> dict | None:
    """Parse a structured payload (JSON object) or return ``None``.

    An empty value means "no payload". A malformed object raises the
    classified usage error so a caller cannot silently send a broken
    structured payload.
    """
    if not raw or not raw.strip():
        return None
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise _usage(f"orch: --payload must be a JSON object: {exc}")
    if not isinstance(data, dict):
        raise _usage("orch: --payload must be a JSON object")
    return data


def _usage(message: str) -> Exception:
    from shared.src.taxonomy_sdc_error import OrchUsageError

    return OrchUsageError(message)
