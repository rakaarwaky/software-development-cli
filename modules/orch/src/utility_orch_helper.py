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
import re
import stat
import subprocess
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any
from uuid import uuid4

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


def utc_stamp() -> str:
    """Public stamp builder (DR-S3-022: one shared implementation)."""
    return _utc_stamp()


#: Filesystem-safe token for worker / gate identifiers: word chars + dash.
#: No dots, slashes, spaces — so names can't escape the Run dir.
_SAFE_TOKEN_RE = re.compile(r"^[A-Za-z0-9_-]+$")


def safe_token(name: str, kind: str) -> str:
    """Validate ``name`` is a filesystem-safe token; return it unchanged.

    Raises ``OrchError`` when the name is empty, contains a separator,
    or would escape the Run dir (e.g. ``../evil``, ``a/b``).
    """
    if not name or not _SAFE_TOKEN_RE.match(name):
        raise OrchError(f"orch: invalid {kind} name {name!r}")
    return name


def _develop_root() -> Path:
    """Return ``~/develop`` (mirrors shared.utility_sdc_common.develop_root)."""
    from shared.src.taxonomy_sdc_constant import DEVELOP_ROOT

    return Path.home() / DEVELOP_ROOT


def _git_repo_slug() -> str:
    """Resolve the repo slug from the git toplevel (no shared import).

    DR-S3-026: strip a trailing ``.git`` before taking the last path/:
    segment, so ``git@host:owner/repo.git`` yields ``repo``.
    """
    try:
        url = subprocess.run(
            ["git", "remote", "get-url", "origin"],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
            shell=False,
        ).stdout.strip()
        if url:
            url = url.removesuffix(".git")
            for sep in ("/", ":"):
                url = url.split(sep)[-1]
            if url:
                return url
        top = subprocess.run(
            ["git", "rev-parse", "--show-toplevel"],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
            shell=False,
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
    the objective, status, and creation time. An uncreatable dir (bad
    permissions, read-only parent) raises the classified ``OrchError``
    with the FRD ``orch: could not create run dir`` message.
    """
    path = Path(run_dir)
    try:
        path.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise OrchError(f"orch: could not create run dir {path}: {exc}")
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


def resolve_run_dir(run_dir: str, repo: str = "") -> str:
    """Return the Run dir to operate on — *pure* path resolution.

    An explicit ``run_dir`` wins; otherwise the repo's current Run dir is
    returned (``~/develop/<repo>/orch/current``). Nothing is created:
    read-only verbs use this so a query can't materialise a phantom Run
    (DR-S2-018). Mutating verbs call ``materialize_run_dir``.
    """
    return run_dir if run_dir else default_run_dir(repo)


def materialize_run_dir(run_dir: str, repo: str = "", objective: str = "") -> str:
    """Resolve the Run dir and materialise it (idempotent create).

    Use from mutating verbs (worker-start, send, gate/task create, ...).
    The optional objective seeds the manifest when a fresh Run is created.
    """
    target = resolve_run_dir(run_dir, repo)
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


def write_pid(
    run_dir: str, worker: str, pid: int, started_at: float | None = None
) -> None:
    """Persist the worker's PID and, when given, its start time.

    Recording the start epoch (DR-S2-009) lets ``stop``/``teardown``
    verify a recorded PID still names the worker before signalling, so
    a reused PID is never SIGTERMed.
    """
    pid_path(run_dir, worker).write_text(f"{pid}\n", encoding="utf-8")
    if started_at is not None:
        started_path = Path(run_dir) / f"{worker}.started"
        started_path.write_text(f"{started_at}\n", encoding="utf-8")


def drop_pid(run_dir: str, worker: str) -> None:
    """Remove the worker's PID + start-time files (idempotent)."""
    pid_path(run_dir, worker).unlink(missing_ok=True)
    (Path(run_dir) / f"{worker}.started").unlink(missing_ok=True)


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


def pid_identity_verified(run_dir: str, worker: str, pid: int | None) -> bool:
    """Return ``True`` when ``pid`` is confirmed to be the recorded worker.

    ``False`` when a start-time record exists and the process's actual
    start time disagrees (PID reuse). ``True`` (trust) when no start
    time was recorded or ``/proc`` is unavailable, so behaviour is
    unchanged where identity can't be checked (DR-S2-009).
    """
    if pid is None:
        return False
    started_file = Path(run_dir) / f"{worker}.started"
    if not started_file.exists():
        return True
    try:
        recorded = float(started_file.read_text(encoding="utf-8").strip())
    except (OSError, ValueError):
        return True
    actual_ticks = _proc_start_ticks(pid)
    if actual_ticks is None:
        return True  # no /proc (non-Linux) — trust the PID file
    try:
        hz = os.sysconf("SC_CLK_TCK")
    except (ValueError, OSError):
        return True
    try:
        btime = int(
            Path("/proc/stat")
            .read_text(encoding="utf-8")
            .split("btime ", 1)[1]
            .splitlines()[0]
            .split()[0]
        )
    except (OSError, IndexError, ValueError):
        return True
    expected = (recorded - btime) * hz
    return abs(actual_ticks - expected) <= 2 * hz


def _proc_start_ticks(pid: int) -> int | None:
    """Return the process's /proc start time in clock ticks (Linux)."""
    try:
        raw = Path(f"/proc/{pid}/stat").read_text(encoding="utf-8", errors="replace")
        # Field 22 (index 21) is starttime; the comm field may hold spaces
        # so split after the closing ')'.
        fields = raw.rsplit(")", 1)[1].split()
        return int(fields[19])
    except (OSError, IndexError, ValueError):
        return None


def write_spec(run_dir: str, worker: str, spec: str, cwd: str = "") -> None:
    """Record the spec text and, when given, the CWD binding."""
    spec_path(run_dir, worker).write_text(spec, encoding="utf-8")
    if cwd:
        cwd_path(run_dir, worker).write_text(cwd, encoding="utf-8")


def read_worker_log_tail(run_dir: str, worker: str, lines: int = 50) -> str:
    """Return the last ``lines`` of the worker's log (``""`` if absent).

    DR-S3-024: read a bounded tail window (last 64 KiB) instead of the
    whole unbounded transcript, so a chatty worker's log stays cheap.
    """
    path = log_path(run_dir, worker)
    if not path.exists():
        return ""
    window = 64 * 1024
    try:
        size = path.stat().st_size
        with path.open("rb") as handle:
            handle.seek(max(0, size - window))
            chunk = handle.read()
    except OSError as exc:
        raise OrchError(f"orch: could not read worker log {path}: {exc}")
    text = chunk.decode("utf-8", errors="replace").splitlines()
    # Drop a possibly-truncated first line when the window cut mid-line.
    if len(text) > lines or size > window:
        text = text[1:]
    return "\n".join(text[-lines:])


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
        # DR-S2-002: fail closed — only an explicit "succeeded" settles as
        # success; a missing/malformed outcome is a failed worker, so a bad
        # signal can never release DAG dependents as if the work succeeded.
        outcome = data.get("outcome")
        if outcome != "succeeded":
            outcome = "failed"
        return {
            "state": "settled",
            "outcome": outcome,
            "summary": data.get("summary", ""),
            "raw": data,
        }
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


def _lock_path(run_dir: str) -> Path:
    """Return the exclusive lock file for the Run's tasks.json."""
    return Path(run_dir) / "tasks.lock"


@contextmanager
def run_lock(run_dir: str) -> Iterator[None]:
    """Serialize read-modify-write over the Run's task document.

    A non-blocking exclusive lock (fcntl.flock) prevents concurrent
    ``task-settle`` from losing updates (DR-S2-008). On non-POSIX (no
    fcntl) the lock is a no-op — the helpers degrade safely.
    """
    lock = _lock_path(run_dir)
    lock.parent.mkdir(parents=True, exist_ok=True)
    handle = lock.open("a+b")
    try:
        try:
            import fcntl

            fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
        except (ImportError, OSError):
            pass  # no-op on platforms without fcntl
        yield
    finally:
        try:
            import fcntl

            fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
        except (ImportError, OSError):
            pass
        handle.close()


def _atomic_write_text(path: Path, text: str) -> None:
    """Write ``text`` atomically via a temp file + os.replace (DR-S2-008)."""
    tmp = path.with_name(f"{path.name}.{os.getpid()}.tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


def write_json_file(path: Path, data: dict[str, Any]) -> None:
    """Write ``data`` as pretty-printed JSON atomically."""
    _atomic_write_text(path, json.dumps(data, indent=2) + "\n")


def orch_usage_error(message: str) -> Exception:
    """Build the classified usage error (exit 2) with an FRD-style message."""
    from shared.src.taxonomy_sdc_error import OrchUsageError

    return OrchUsageError(message)


def orch_runtime_error(message: str) -> Exception:
    """Build the classified runtime error (exit 1)."""
    from shared.src.taxonomy_sdc_error import OrchError

    return OrchError(message)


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
    return safe_token(agent, "agent")


def _read_inbox_records(path: Path) -> list[dict[str, Any]]:
    """Read one inbox JSONL into records (OrchError on malformed line)."""
    records: list[dict[str, Any]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            record = json.loads(line)
        except json.JSONDecodeError as exc:
            raise OrchError(f"orch: malformed inbox record in {path}: {exc}")
        if not isinstance(record, dict):
            raise OrchError(f"orch: inbox record in {path} must be an object")
        records.append(record)
    return records


def send_message(
    run_dir: str,
    to: str,
    from_agent: str,
    mtype: str,
    body: str,
    payload: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Append one message to the recipient's inbox file.

    Returns the record that was appended (with its unique ``id`` and
    ``at`` timestamp). Missing recipient (DR-S2-004) and empty
    ``worker_done`` body (DR-S2-013) raise the *usage* error (exit 2)
    with the FRD-mandated message text.
    """
    if not to:
        raise orch_usage_error("orch: send requires --to <recipient>")
    if mtype == ORCH_MSG_WORKER_DONE and not body.strip():
        raise orch_usage_error("orch: worker_done requires --body")
    record: dict[str, Any] = {
        # DR-S2-015: uuid4 hex — unique across workers and reboots, no
        # same-millisecond collisions and no boot-relative epoch.
        "id": uuid4().hex,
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
    try:
        return _read_inbox_records(path)
    except OSError as exc:
        raise OrchError(f"orch: could not read inbox {path}: {exc}")


# ─── Inbox read cursor (unread count, DR-S2-016) ───────────────────────


def _cursor_path(run_dir: str, agent: str) -> Path:
    safe = _safe_agent_name(agent)
    return Path(run_dir) / "inbox" / f"{safe}.read"


def read_cursor(run_dir: str, agent: str) -> int:
    """Return how many messages of ``agent``'s inbox were last read."""
    path = _cursor_path(run_dir, agent)
    if not path.exists():
        return 0
    try:
        return int(path.read_text(encoding="utf-8").strip())
    except (OSError, ValueError):
        return 0


def mark_read(run_dir: str, agent: str, count: int) -> None:
    """Persist the read cursor (only when the agent has an inbox file).

    A Run with no mailbox yet stays file-clean (read-only verbs must not
    materialise state, DR-S2-018).
    """
    if not inbox_path(run_dir, agent).exists():
        return
    _cursor_path(run_dir, agent).write_text(f"{count}\n", encoding="utf-8")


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
    """Return every gate with its resolution state (``""`` = open).

    Gate ids are validated dot-free tokens at create/resolve
    (DR-S2-014), so the suffix is parsed with ``rpartition`` on the
    *last* dot.
    """
    base = Path(run_dir)
    gates: dict[str, dict[str, str]] = {}
    for path in base.iterdir():
        if not path.name.startswith("gate-") or not path.is_file():
            continue
        stem, _, suffix = path.name.rpartition(".")
        if suffix not in ("subject", "context", "resolution"):
            continue
        gate_id = stem[len("gate-") :]
        if not gate_id:
            continue
        entry = gates.setdefault(
            gate_id,
            {
                "gate": gate_id,
                "subject": "",
                "context": "",
                "resolution": "",
                "state": "open",
            },
        )
        if suffix == "subject":
            entry["subject"] = path.read_text(encoding="utf-8").strip()
        elif suffix == "context":
            entry["context"] = path.read_text(encoding="utf-8").strip()
        else:
            entry["resolution"] = path.read_text(encoding="utf-8").strip()
            entry["state"] = "resolved"
    return [gates[k] for k in sorted(gates)]


def settle_workers(run_dir: str) -> dict[str, Any]:
    """Kill every live worker in the Run and drop all PID files.

    Idempotent: a worker that already exited is skipped. Returns a
    per-worker settle report. A kill that *failed* (e.g. EPERM) is
    listed under ``failed`` and its PID file is kept so the live worker
    remains trackable (DR-S2-009 / DR-S3-025); a kill is only reported
    as ``killed`` after it demonstrably succeeded.
    """
    report: dict[str, Any] = {"settled": [], "killed": [], "absent": [], "failed": []}
    for worker in all_worker_names(run_dir):
        pid = read_pid(run_dir, worker)
        alive = pid_alive(pid)
        if pid is not None and alive:
            if not pid_identity_verified(run_dir, worker, pid):
                # Recorded PID was reused by another process: do not kill it.
                report["failed"].append(worker)
                continue
            try:
                os.kill(pid, 15)  # SIGTERM
                report["killed"].append(worker)
                drop_pid(run_dir, worker)
            except OSError:
                report["failed"].append(worker)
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
    """Return task ids whose dependencies are all settled-and-succeeded.

    DR-S1-001: a dependency that is not in the DAG is *blocking*, not
    ignored — dangling references must never release a task early.
    """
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
            dep in by_id and task_status(run_dir, dep) == TASK_SUCCEEDED for dep in deps
        ):
            ready.append(tid)
    return ready
