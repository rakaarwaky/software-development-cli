"""Orch Run-directory mechanics (AES utility layer).

Stateless helpers for the file-based orchestration lane: resolving the
Run directory, writing/reading worker PID / log / spec / signal files,
appending and reading the two-way mailbox (JSONL), and gate + task
files. No stateful objects, no contract impls — only pure functions and
``Path``/``subprocess`` calls.

Every helper takes an explicit ``run_dir`` so the caller (a capability)
decides which Run is in scope; a capability with an empty
``request.run_dir`` resolves it from the repo before calling in.
"""

from __future__ import annotations

import json
import os
import stat
import subprocess
from pathlib import Path
from typing import Any

from shared.src.taxonomy_sdc_error import OrchError

#: Subdir under ``~/develop/<repo>/`` holding orchestration Runs.
ORCH_SUBDIR: str = "orch"

#: Manifest status values for a Run.
ORCH_RUN_ACTIVE: str = "active"
ORCH_RUN_SETTLED: str = "settled"

#: Message types the two-way mailbox carries.
ORCH_MSG_WORKER_DONE: str = "worker_done"
ORCH_MSG_REPORT: str = "report"
ORCH_MSG_QUESTION: str = "question"
ORCH_MSG_REPLY: str = "reply"
ORCH_MSG_HANDOFF: str = "handoff"

#: Gate resolutions.
GATE_APPROVED: str = "approved"
GATE_DENIED: str = "denied"

#: Task statuses.
TASK_PENDING: str = "pending"
TASK_RUNNING: str = "running"
TASK_SUCCEEDED: str = "succeeded"
TASK_FAILED: str = "failed"


def _utc_stamp() -> str:
    """Return an ISO-8601 UTC timestamp (no sub-second noise)."""
    from datetime import datetime, timezone

    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _develop_root() -> Path:
    """Return ``~/develop`` (mirrors shared.utility_sdc_common.develop_root)."""
    from shared.src.taxonomy_sdc_constant import DEVELOP_ROOT

    return Path.home() / DEVELOP_ROOT


def _git_repo_slug() -> str:
    """Resolve the repo slug from the git toplevel (no shared import)."""
    try:
        url = subprocess.run(
            ["git", "remote", "get-url", "origin"],
            capture_output=True, text=True, timeout=5, check=False, shell=False,
        ).stdout.strip()
        if url:
            for sep in (".git", "/", ":"):
                url = url.split(sep)[-1]
            if url:
                return url
        top = subprocess.run(
            ["git", "rev-parse", "--show-toplevel"],
            capture_output=True, text=True, timeout=5, check=False, shell=False,
        ).stdout.strip()
        return top.rsplit("/", 1)[-1] if top else "default"
    except (OSError, subprocess.SubprocessError):
        return "default"


def default_run_dir(repo: str = "") -> str:
    """Return the current Run dir for ``repo`` under ``~/develop``.

    When ``repo`` is empty it is resolved from the git toplevel. The
    directory is not created — only its canonical path is returned, so
    callers decide when to materialise a Run.
    """
    if not repo:
        repo = _git_repo_slug()
    return str(_develop_root() / repo / ORCH_SUBDIR / "current")


def ensure_run_dir(run_dir: str, objective: str = "") -> Path:
    """Create (idempotently) the Run directory and its manifest.

    When the Run already exists, the manifest is left untouched and the
    objective is not overwritten. A fresh Run writes ``run.json`` with
    the objective, status, and creation time.
    """
    path = Path(run_dir)
    path.mkdir(parents=True, exist_ok=True)
    try:
        path.chmod(stat.S_IRWXU)
    except OSError:
        pass
    manifest = path / "run.json"
    if not manifest.exists():
        write_json_file(
            manifest,
            {
                "id": path.name,
                "objective": objective,
                "status": ORCH_RUN_ACTIVE,
                "created_at": _utc_stamp(),
            },
        )
    return path


def resolve_run_dir(run_dir: str, repo: str = "", objective: str = "") -> str:
    """Return the Run dir to operate on, creating a fresh Run if needed.

    An explicit ``run_dir`` wins. Otherwise the repo's current Run dir is
    used, and it is materialised (with the optional objective) so a skill
    can drive one Run across many invocations.
    """
    target = run_dir if run_dir else default_run_dir(repo)
    ensure_run_dir(target, objective)
    return target


def pid_path(run_dir: str, worker: str) -> Path:
    """Return ``<run_dir>/<worker>.pid``."""
    return Path(run_dir) / f"{worker}.pid"


def log_path(run_dir: str, worker: str) -> Path:
    """Return ``<run_dir>/<worker>.log``."""
    return Path(run_dir) / f"{worker}.log"


def spec_path(run_dir: str, worker: str) -> Path:
    """Return ``<run_dir>/<worker>.spec``."""
    return Path(run_dir) / f"{worker}.spec"


def done_path(run_dir: str, worker: str) -> Path:
    """Return ``<run_dir>/<worker>.done.json``."""
    return Path(run_dir) / f"{worker}.done.json"


def blocked_path(run_dir: str, worker: str) -> Path:
    """Return ``<run_dir>/<worker>.blocked.json``."""
    return Path(run_dir) / f"{worker}.blocked.json"


def cwd_path(run_dir: str, worker: str) -> Path:
    """Return ``<run_dir>/<worker>.cwd`` (CWD binding record)."""
    return Path(run_dir) / f"{worker}.cwd"


def read_pid(run_dir: str, worker: str) -> int | None:
    """Return the worker's PID, or ``None`` when no PID file exists / is stale."""
    path = pid_path(run_dir, worker)
    if not path.exists():
        return None
    try:
        return int(path.read_text(encoding="utf-8").strip())
    except (OSError, ValueError):
        return None


def write_pid(run_dir: str, worker: str, pid: int) -> None:
    """Persist the worker's PID."""
    pid_path(run_dir, worker).write_text(f"{pid}\n", encoding="utf-8")


def drop_pid(run_dir: str, worker: str) -> None:
    """Remove the worker's PID file (idempotent)."""
    pid_path(run_dir, worker).unlink(missing_ok=True)


def pid_alive(pid: int | None) -> bool:
    """Return ``True`` when ``pid`` names a live process (``kill -0``)."""
    if pid is None or pid <= 0:
        return False
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OSError:
        return False
    return True


def write_spec(run_dir: str, worker: str, spec: str, cwd: str = "") -> None:
    """Record the spec text and, when given, the CWD binding."""
    spec_path(run_dir, worker).write_text(spec, encoding="utf-8")
    if cwd:
        cwd_path(run_dir, worker).write_text(cwd, encoding="utf-8")


def read_worker_log_tail(run_dir: str, worker: str, lines: int = 50) -> str:
    """Return the last ``lines`` of the worker's log (``""`` if absent)."""
    path = log_path(run_dir, worker)
    if not path.exists():
        return ""
    try:
        data = path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError as exc:
        raise OrchError(f"orch: could not read worker log {path}: {exc}")
    return "\n".join(data[-lines:])


def read_signal(run_dir: str, worker: str) -> dict[str, Any]:
    """Read the worker's outcome signal.

    Returns one of:
      {"state": "running", ...}   — neither signal file yet
      {"state": "settled", "outcome": "succeeded"|"failed", "summary": ...}
      {"state": "blocked", "message": ...}

    ``.blocked.json`` takes precedence over ``.done.json`` when both
    exist (a worker that blocked did not produce a usable outcome).
    """
    blocked = blocked_path(run_dir, worker)
    if blocked.exists():
        data = _load_json(blocked, "blocked")
        return {"state": "blocked", "message": data.get("message", ""), "raw": data}
    done = done_path(run_dir, worker)
    if done.exists():
        data = _load_json(done, "done")
        outcome = data.get("outcome", "succeeded")
        if outcome not in ("succeeded", "failed"):
            outcome = "succeeded"
        return {"state": "settled", "outcome": outcome, "summary": data.get("summary", ""), "raw": data}
    return {"state": "running"}


def _load_json(path: Path, what: str) -> dict[str, Any]:
    try:
        raw = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise OrchError(f"orch: could not read {what} file {path}: {exc}")
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise OrchError(f"orch: malformed {what} file {path}: {exc}")
    if not isinstance(data, dict):
        raise OrchError(f"orch: {what} file {path} must be a JSON object")
    return data


def write_json_file(path: Path, data: dict[str, Any]) -> None:
    """Write ``data`` as pretty-printed JSON (atomic-enough for this lane)."""
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def read_json_file(path: Path, what: str) -> dict[str, Any]:
    """Read ``path`` as a JSON object (``OrchError`` when missing/malformed)."""
    if not path.exists():
        raise OrchError(f"orch: {what} file not found: {path}")
    return _load_json(path, what)


def all_worker_names(run_dir: str) -> list[str]:
    """Return every worker name that has a PID, spec, log, or signal file."""
    base = Path(run_dir)
    names: set[str] = set()
    for path in base.iterdir():
        if not path.is_file():
            continue
        for suffix in (".pid", ".spec", ".log", ".done.json", ".blocked.json"):
            if path.name.endswith(suffix):
                names.add(path.name[: -len(suffix)])
                break
    return sorted(names)


# ─── Two-way mailbox (JSONL inboxes) ──────────────────────────────────────


def inbox_path(run_dir: str, agent: str) -> Path:
    """Return ``<run_dir>/inbox/<agent>.jsonl`` (parent created on write)."""
    safe = _safe_agent_name(agent)
    return Path(run_dir) / "inbox" / f"{safe}.jsonl"


def _safe_agent_name(agent: str) -> str:
    """Validate an agent name is a filesystem-safe token."""
    if not agent or any(ch in agent for ch in (os.sep, "/", "\\", " ")):
        raise OrchError(f"orch: invalid agent name {agent!r}")
    return agent


def send_message(
    run_dir: str,
    to: str,
    from_agent: str,
    mtype: str,
    body: str,
    payload: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Append one message to the recipient's inbox file.

    Returns the record that was appended (with its ``id`` and
    ``at`` timestamp) so the caller can echo it back to the caller.
    """
    if not to:
        raise OrchError("orch: send requires a recipient (--to)")
    if mtype == ORCH_MSG_WORKER_DONE and not body.strip():
        raise OrchError("orch: a worker_done message must carry a non-empty body")
    record: dict[str, Any] = {
        "id": f"m-{int(_monotonic())}",
        "from": from_agent,
        "to": to,
        "type": mtype or ORCH_MSG_REPORT,
        "body": body,
        "at": _utc_stamp(),
    }
    if payload:
        record["payload"] = payload
    path = inbox_path(run_dir, to)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record) + "\n")
    return record


def read_inbox(run_dir: str, agent: str) -> list[dict[str, Any]]:
    """Return every message in one agent's inbox (in append order)."""
    path = inbox_path(run_dir, agent)
    if not path.exists():
        return []
    records: list[dict[str, Any]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            records.append(json.loads(line))
        except json.JSONDecodeError as exc:
            raise OrchError(f"orch: malformed inbox record in {path}: {exc}")
    return records


def _monotonic() -> int:
    """Return a coarse monotonic counter for message ids (ms-resolution)."""
    import time

    return int(time.monotonic() * 1000)


# ─── Gates ─────────────────────────────────────────────────────────────────


def gate_paths(run_dir: str, gate: str) -> dict[str, Path]:
    """Return the subject/context/resolution file paths for one gate."""
    base = Path(run_dir)
    return {
        "subject": base / f"gate-{gate}.subject",
        "context": base / f"gate-{gate}.context",
        "resolution": base / f"gate-{gate}.resolution",
    }


def list_gates(run_dir: str) -> list[dict[str, str]]:
    """Return every gate with its resolution state (``""`` = open)."""
    base = Path(run_dir)
    gates: dict[str, dict[str, str]] = {}
    for path in base.iterdir():
        if not path.name.startswith("gate-") or not path.is_file():
            continue
        stem, _, suffix = path.name.partition(".")
        gate_id = stem[len("gate-") :]
        if gate_id.endswith((".subject", ".context", ".resolution")):
            gate_id = gate_id.rsplit(".", 1)[0]
        if not gate_id:
            continue
        entry = gates.setdefault(gate_id, {"gate": gate_id, "subject": "", "context": "", "resolution": "", "state": "open"})
        if suffix == "subject":
            entry["subject"] = path.read_text(encoding="utf-8").strip()
        elif suffix == "context":
            entry["context"] = path.read_text(encoding="utf-8").strip()
        elif suffix == "resolution":
            entry["resolution"] = path.read_text(encoding="utf-8").strip()
            entry["state"] = "resolved"
    return [gates[k] for k in sorted(gates)]


def settle_workers(run_dir: str) -> dict[str, Any]:
    """Kill every live worker in the Run and drop all PID files.

    Idempotent: a worker that already exited is skipped. Returns a
    per-worker settle report.
    """
    report: dict[str, Any] = {"settled": [], "killed": [], "absent": []}
    for worker in all_worker_names(run_dir):
        pid = read_pid(run_dir, worker)
        alive = pid_alive(pid)
        if alive:
            try:
                os.kill(pid, 15)  # SIGTERM
            except OSError:
                pass
            report["killed"].append(worker)
        else:
            report["absent" if pid is None else "settled"].append(worker)
        drop_pid(run_dir, worker)
    return report


# ─── Task DAG ─────────────────────────────────────────────────────────────


def tasks_path(run_dir: str) -> Path:
    """Return ``<run_dir>/tasks.json``."""
    return Path(run_dir) / "tasks.json"


def read_tasks(run_dir: str) -> dict[str, Any]:
    """Return the task DAG document (empty shape when absent)."""
    path = tasks_path(run_dir)
    if not path.exists():
        return {"tasks": []}
    data = read_json_file(path, "tasks")
    if "tasks" not in data or not isinstance(data["tasks"], list):
        raise OrchError(f"orch: tasks file {path} must carry a 'tasks' list")
    return data


def write_tasks(run_dir: str, doc: dict[str, Any]) -> None:
    """Persist the task DAG document."""
    write_json_file(tasks_path(run_dir), doc)


def task_status(run_dir: str, task_id: str) -> str:
    """Return the status of one task from the DAG document.

    A task is settled (succeeded/failed) when a worker named ``<task_id>``
    has a ``.done.json`` or ``.blocked.json``; it is running when a live
    PID exists; otherwise pending. The on-disk status field (when the
    caller has recorded one via ``task-settle``) takes precedence.
    """
    doc = read_tasks(run_dir)
    for task in doc["tasks"]:
        if task.get("id") != task_id:
            continue
        recorded = task.get("status", "")
        if recorded in (TASK_SUCCEEDED, TASK_FAILED, TASK_RUNNING):
            return recorded
        signal = read_signal(run_dir, task_id)
        if signal["state"] == "settled":
            return TASK_SUCCEEDED if signal["outcome"] == "succeeded" else TASK_FAILED
        if signal["state"] == "blocked":
            return TASK_FAILED
        pid = read_pid(run_dir, task_id)
        if pid_alive(pid):
            return TASK_RUNNING
        return TASK_PENDING
    raise OrchError(f"orch: unknown task {task_id!r}")


def ready_tasks(run_dir: str) -> list[str]:
    """Return task ids whose dependencies are all settled-and-succeeded."""
    doc = read_tasks(run_dir)
    tasks = doc["tasks"]
    by_id = {t.get("id"): t for t in tasks}
    ready: list[str] = []
    for task in tasks:
        tid = task.get("id", "")
        if task_status(run_dir, tid) in (TASK_SUCCEEDED, TASK_FAILED, TASK_RUNNING):
            continue
        deps = task.get("depends_on", []) or []
        if all(
            task_status(run_dir, dep) == TASK_SUCCEEDED for dep in deps if dep in by_id
        ):
            ready.append(tid)
    return ready
