"""Orch two-way mailbox capability (AES capabilities layer).

Implements ``IOrchMailboxProtocol``: the file-based two-way messaging
lane. ``send`` appends a message to the recipient's inbox JSONL file;
``inbox`` lists one agent's mailbox and marks its read cursor;
``reply`` is a convenience send back to the original sender's inbox.

This is the "worker sends a report back to the coordinator" primitive:
a worker (or the coordinator) that finishes a task calls
``sdc orch send --to <coordinator> --type worker_done --body "<report>"``,
which lands in the coordinator's inbox; the coordinator reads it with
``sdc orch inbox --as <coordinator>`` and answers with
``sdc orch reply --to <worker> --body "<instruction>"`` (or spawns a
fresh worker — this lane has no persistent dispatch handle, so a
follow-up task is a new worker, not a live-session handoff).

Unread semantics (DR-S2-016): each agent has a read-cursor file
(``inbox/<agent>.read``). ``inbox`` reports the messages added since
the last read, then advances the cursor — so the unread count can
actually decrease between polls.
"""

from __future__ import annotations

import json

from orch.src.contract_orch_protocol import IOrchMailboxProtocol
from orch.src.taxonomy_orch_request import OrchRequest, OrchResult
from orch.src.utility_orch_helper import (
    ORCH_MSG_REPLY,
    ORCH_MSG_REPORT,
    inbox_path,
    mark_read,
    materialize_run_dir,
    read_cursor,
    read_inbox,
    resolve_run_dir,
    safe_token,
    send_message,
)

# ─── Block 1: Module Declaration ──────────────────────────────────────


class CapabilitiesOrchMailbox(IOrchMailboxProtocol):
    """Two-way file-based messaging capability."""

    def __init__(self) -> None:
        pass

    # ─── Block 2: Module Contract ──────────────────────────────────────

    def send(self, request: OrchRequest) -> OrchResult:
        run_dir = materialize_run_dir(request.run_dir, request.repo)
        payload = _parse_payload(request.payload)
        if request.to:
            safe_token(request.to, "agent")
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
                "inbox": str(inbox_path(run_dir, record["to"])),
            },
            exit_code=0,
        )

    def reply(self, request: OrchRequest) -> OrchResult:
        """Reply to the original sender's inbox.

        ``--to`` is required (DR-S2-004): replying with no recipient
        would self-deliver the message, so the verb fails instead.
        """
        run_dir = materialize_run_dir(request.run_dir, request.repo)
        sender = request.to
        if not sender:
            raise _usage("orch: reply requires --to <sender>")
        safe_token(sender, "agent")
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
        # Unread = messages added after the last read; reading now marks
        # everything present as read (cursor only advances forward).
        seen = read_cursor(run_dir, agent)
        unread = max(0, len(records) - seen)
        mark_read(run_dir, agent, len(records))
        return OrchResult(
            payload={
                "agent": agent,
                "count": len(records),
                "unread": unread,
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
    """Build the classified usage error for this capability."""
    from orch.src.utility_orch_helper import orch_usage_error

    return orch_usage_error(message)
