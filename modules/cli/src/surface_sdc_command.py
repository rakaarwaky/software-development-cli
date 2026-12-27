"""CLI surface — command handlers for the ``sdc`` verbs (AES surface layer).

Dispatches ``sdc <subcommand> [flags]`` to the host / memory / planner /
capabilities via their contract aggregates. The surface is a thin
translator: argv becomes a request, the capability returns a typed
result, and the surface renders JSON to stdout.

Exit-code contract (primary agent-readable state signal):
  0  success
  1  classified runtime failure (host: not a git repo; memory: I/O error;
     planner: unwired capability ``PlanNotWiredError``; plan DAG invalid
     ``PlanValidationError``)
  2  usage error (unknown subcommand, missing required arg; plan file
     unreadable ``PlanUsageError``; workspace id ``WorkspaceIdError``)
  3  timeout (memory lock ``LockTimeoutError``)
  4  memory spec error (malformed JSON on stdin, ``SpecError``); plan
     parse error — missing ``## PR Plan`` section or no entries
     (``PlanParseError``)

Classified-error stderr format: every classified exception is emitted as
a single compact JSON object on stderr —
``json.dumps({"error": str(exc), "class": type(exc).__name__})`` — with no
indentation, so consumers of ``sdc`` stderr parse one shape regardless of
subcommand. The plan report shape (``{"valid", "errors"}``) on stdout is
the result payload, not an error object, and keeps its own indentation.
"""

from __future__ import annotations

import argparse
import json
import sys
from typing import cast

from host.src.taxonomy_host_request import HostRequest, HostResult
from issue.src.taxonomy_issue_request import IssueRequest, IssueResult
from memory.src.taxonomy_memory_request import MemoryRequest, MemoryResult
from orch.src.taxonomy_orch_request import OrchRequest, OrchResult
from planner.src.taxonomy_planner_request import PlanRequest, PlanResult
from shared.src.taxonomy_sdc_error import (
    HostError,
    IssueNotWiredError,
    IssueUsageError,
    LockTimeoutError,
    MemoryHelperError,
    MemoryUsageError,
    OrchError,
    OrchNotWiredError,
    OrchUsageError,
    PlanNotWiredError,
    PlanParseError,
    PlanUsageError,
    PlanValidationError,
    SpecError,
    WatchlistError,
    WatchlistUsageError,
    WorkspaceIdError,
    WorktreeError,
    WorktreeNotWiredError,
    WorktreeSpecError,
    WorktreeUsageError,
)
from watchlist.src.taxonomy_watchlist_vo import (
    WatchlistRequest,
    WatchlistResult,
)
from worktree.src.taxonomy_worktree_request import (
    WorktreeRequest,
    WorktreeResult,
)


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="sdc",
        description="Software Development CLI — consolidates implement/planner/execute-plan helpers.",
    )
    sub = parser.add_subparsers(dest="subcommand", required=True)

    # sdc host <setup|cleanup>
    host = sub.add_parser("host", help="Host helpers (artifact root setup/cleanup).")
    host_sub = host.add_subparsers(dest="host_cmd", required=True, metavar="<command>")
    host_setup = host_sub.add_parser(
        "setup", help="Create artifact root; print JSON {python, scratch_dir, run_id}."
    )
    host_setup.add_argument(
        "--subdir",
        required=True,
        choices=[
            "implement",
            "plan",
            "planner",
            "execute",
            "execute-plan",
            "grill",
            "deep-review",
            "deep-clean",
            "dogfood",
            "debug",
            "issue-worker",
            "issue",
            "pr-babysit",
        ],
        help="Per-skill artifact subdir under ~/develop/<repo_slug>/ (skill-name aliases accepted).",
    )
    host_cleanup = host_sub.add_parser(
        "cleanup", help="Unlink files; missing paths are ok."
    )
    host_cleanup.add_argument("paths", nargs="+", help="Files to unlink.")

    # sdc memory <path|read|update|top>
    mem = sub.add_parser("memory", help="Workspace-scoped memory file manager.")
    mem_sub = mem.add_subparsers(dest="memory_cmd", required=True, metavar="<command>")
    mem_sub.add_parser("path", help="Print the memory file path for this workspace.")
    mem_sub.add_parser(
        "read", help="Print the memory file contents (empty if missing)."
    )
    mem_update = mem_sub.add_parser(
        "update",
        help="Merge a JSON spec from stdin (or --file) into the memory file under an exclusive lock.",
    )
    mem_update.add_argument(
        "--file",
        help="Read the JSON spec from this path instead of stdin.",
    )
    mem_top = mem_sub.add_parser(
        "top",
        help="Print the top N common issue patterns as JSON (read-only).",
    )
    mem_top.add_argument(
        "--n",
        type=_positive_int,
        default=10,
        help="Number of top patterns to return (default: 10).",
    )
    mem_top.add_argument(
        "--category",
        help="Restrict to this category (case-insensitive).",
    )

    # sdc validate-plan <plan-doc-path>
    vp = sub.add_parser(
        "validate-plan",
        help="Validate the PR Plan DAG in a plan document.",
    )
    vp.add_argument("path", help="Path to the plan document.")

    # sdc issue <scan|open>
    issue = sub.add_parser(
        "issue",
        help="Issue-worker pipeline (spec docs -> GitHub issues).",
    )
    issue_sub = issue.add_subparsers(
        dest="issue_cmd", required=True, metavar="<command>"
    )

    issue_scan = issue_sub.add_parser(
        "scan", help="Parse AES spec docs into PR-grouped JSON."
    )
    issue_scan.add_argument(
        "--path",
        default="",
        help="Path to the AES repo (default: cwd).",
    )

    issue_open = issue_sub.add_parser(
        "open", help="Open GitHub issues from an LLM-written issue.json file."
    )
    issue_open.add_argument(
        "--path",
        required=True,
        help="Path to the issue.json file.",
    )

    # sdc worktree <create|rm|ls>
    wt = sub.add_parser(
        "worktree",
        help="Native git worktree manager (Orca replacement); JSON manifest under ~/develop.",
    )
    wt_sub = wt.add_subparsers(dest="worktree_cmd", required=True, metavar="<command>")

    wt_create = wt_sub.add_parser(
        "create", help="Create a git worktree and persist its manifest."
    )
    wt_create.add_argument("--name", required=True, help="Worktree name (manifest id).")

    wt_rm = wt_sub.add_parser("rm", help="Remove a git worktree and its manifest.")
    wt_rm.add_argument(
        "--name", required=True, help="Worktree name (manifest id) to remove."
    )

    wt_ls = wt_sub.add_parser("ls", help="List worktree manifests as JSON.")
    wt_ls.add_argument(
        "--repo", required=True, help="Repo slug to list worktrees for."
    )

    # sdc watchlist <list|add|remove>
    watchlist = sub.add_parser(
        "watchlist", help="Repo watchlist (list | add | remove against ~/develop/repo.json)."
    )
    wl_sub = watchlist.add_subparsers(dest="watchlist_cmd", required=True, metavar="<command>")

    wl_list = wl_sub.add_parser("list", help="List tracked repos as JSON (optional --repo filter).")
    wl_list.add_argument("--repo", default="", help="Repo name filter (list only).")

    wl_add = wl_sub.add_parser("add", help="Add or update a repo entry (merge semantics).")
    wl_add.add_argument("--name", required=True, help="Repo name.")
    wl_add.add_argument("--path", default="", help="Local clone path.")
    wl_add.add_argument("--url", default="", help="GitHub repo URL (owner/repo).")
    wl_add.add_argument("--branch", default="", help="Base branch.")
    wl_add.add_argument("--ci-yaml", default="", help="ci.yaml status.")
    wl_add.add_argument("--mergify-yaml", default="", help="mergify.yaml status.")
    wl_add.add_argument("--release-yaml", default="", help="release.yaml status.")

    wl_remove = wl_sub.add_parser("remove", help="Remove a repo entry.")
    wl_remove.add_argument("--name", required=True, help="Repo name to remove.")

    # sdc orch <run-create|worker-start|...>
    orch = sub.add_parser(
        "orch",
        help="File-based orchestration lane: spawn headless CLI workers, "
        "two-way mailbox, decision gates, task DAGs (Orca replacement).",
    )
    orch_sub = orch.add_subparsers(dest="orch_cmd", required=True, metavar="<command>")

    _orc_run_create = orch_sub.add_parser(
        "run-create",
        help="Create a fresh Run dir with its manifest; print its path.",
    )
    _orc_run_create.add_argument("--repo", default="", help="Repo slug (default: git toplevel).")
    _orc_run_create.add_argument("--objective", default="", help="One-line run objective.")

    _orc_run_use = orch_sub.add_parser(
        "run-use",
        help="Resume coordinating the repo's current Run; print its path.",
    )
    _orc_run_use.add_argument("--repo", default="", help="Repo slug (default: git toplevel).")

    _orc_worker_start = orch_sub.add_parser(
        "worker-start",
        help="Launch a headless CLI worker in the background; record its PID.",
    )
    _orc_worker_start.add_argument("--worker", required=True, help="Worker name (<role>-r<round>).")
    _orc_worker_start.add_argument("--cli", required=True, help="Headless CLI command (absolute path recommended).")
    _orc_worker_start.add_argument("--spec", required=True, help="Task spec passed as the CLI's -p argument.")
    _orc_worker_start.add_argument("--cwd", default="", help="Worker working directory (CWD binding).")
    _orc_worker_start.add_argument("--repo", default="", help="Repo slug (Run dir scope).")
    _orc_worker_start.add_argument("--run-dir", default="", help="Explicit Run dir (overrides --repo).")
    _orc_worker_start.add_argument("--no-session", action="store_true", help="Pass --no-session to the CLI.")
    _orc_worker_start.add_argument("--model", default="", help="Model override flag value.")
    _orc_worker_start.add_argument("--extra-args", default="", help="Extra CLI flags inserted before the spec.")

    _orc_worker_show = orch_sub.add_parser(
        "worker-show", help="Inspect one worker (alive?, state?, last signal files?)."
    )
    _orc_worker_show.add_argument("--worker", required=True, help="Worker name.")
    _orc_worker_show.add_argument("--repo", default="", help="Repo slug (Run dir scope).")
    _orc_worker_show.add_argument("--run-dir", default="", help="Explicit Run dir.")

    _orc_worker_read = orch_sub.add_parser(
        "worker-read", help="Return the last N lines of one worker's log."
    )
    _orc_worker_read.add_argument("--worker", required=True, help="Worker name.")
    _orc_worker_read.add_argument("--lines", type=int, default=50, help="Number of log lines (default 50).")
    _orc_worker_read.add_argument("--repo", default="", help="Repo slug (Run dir scope).")
    _orc_worker_read.add_argument("--run-dir", default="", help="Explicit Run dir.")

    _orc_worker_stop = orch_sub.add_parser(
        "worker-stop", help="Fence + SIGTERM one stuck worker; drop its PID file."
    )
    _orc_worker_stop.add_argument("--worker", required=True, help="Worker name.")
    _orc_worker_stop.add_argument("--repo", default="", help="Repo slug (Run dir scope).")
    _orc_worker_stop.add_argument("--run-dir", default="", help="Explicit Run dir.")

    _orc_worker_wait = orch_sub.add_parser(
        "worker-wait",
        help="Block (bounded) until one worker settles or the timeout elapses.",
    )
    _orc_worker_wait.add_argument("--worker", required=True, help="Worker name.")
    _orc_worker_wait.add_argument("--timeout", type=int, default=300, help="Max seconds to wait (default 300).")
    _orc_worker_wait.add_argument("--poll", type=int, default=10, help="Seconds between polls (default 10).")
    _orc_worker_wait.add_argument("--repo", default="", help="Repo slug (Run dir scope).")
    _orc_worker_wait.add_argument("--run-dir", default="", help="Explicit Run dir.")

    _orc_worker_teardown = orch_sub.add_parser(
        "worker-teardown",
        help="Settle every live worker in the Run (idempotent SIGTERM + PID drop).",
    )
    _orc_worker_teardown.add_argument("--repo", default="", help="Repo slug (Run dir scope).")
    _orc_worker_teardown.add_argument("--run-dir", default="", help="Explicit Run dir.")

    _orc_send = orch_sub.add_parser(
        "send", help="Append a message to a recipient's inbox file (two-way mailbox)."
    )
    _orc_send.add_argument("--to", required=True, help="Recipient agent name (inbox file).")
    _orc_send.add_argument("--from", dest="from_agent", default="", help="Sender agent name (default: coordinator).")
    _orc_send.add_argument("--type", default="report", help="Message type (worker_done, report, question, handoff).")
    _orc_send.add_argument("--body", default="", help="Message body text.")
    _orc_send.add_argument("--payload", default="", help="Optional structured JSON payload object.")
    _orc_send.add_argument("--repo", default="", help="Repo slug (Run dir scope).")
    _orc_send.add_argument("--run-dir", default="", help="Explicit Run dir.")

    _orc_reply = orch_sub.add_parser(
        "reply", help="Append a reply to the original sender's inbox file."
    )
    _orc_reply.add_argument("--to", required=True, help="Original sender's agent name.")
    _orc_reply.add_argument("--from", dest="from_agent", default="", help="Replier agent name (default: coordinator).")
    _orc_reply.add_argument("--body", default="", help="Reply body text.")
    _orc_reply.add_argument("--type", default="reply", help="Message type (default: reply).")
    _orc_reply.add_argument("--payload", default="", help="Optional structured JSON payload object.")
    _orc_reply.add_argument("--repo", default="", help="Repo slug (Run dir scope).")
    _orc_reply.add_argument("--run-dir", default="", help="Explicit Run dir.")

    _orc_inbox = orch_sub.add_parser(
        "inbox", help="List one agent's inbox messages (JSONL) as JSON."
    )
    _orc_inbox.add_argument("--as", dest="from_agent", default="", help="Agent whose inbox to read (default: coordinator).")
    _orc_inbox.add_argument("--repo", default="", help="Repo slug (Run dir scope).")
    _orc_inbox.add_argument("--run-dir", default="", help="Explicit Run dir.")

    _orc_gate_create = orch_sub.add_parser(
        "gate-create", help="Create an open decision gate with a subject."
    )
    _orc_gate_create.add_argument("--gate", required=True, help="Gate id (numeric token).")
    _orc_gate_create.add_argument("--subject", required=True, help="What the gate is about.")
    _orc_gate_create.add_argument("--context", default="", help="Supporting context.")
    _orc_gate_create.add_argument("--repo", default="", help="Repo slug (Run dir scope).")
    _orc_gate_create.add_argument("--run-dir", default="", help="Explicit Run dir.")

    _orc_gate_resolve = orch_sub.add_parser(
        "gate-resolve", help="Resolve an open gate (approved or denied + note)."
    )
    _orc_gate_resolve.add_argument("--gate", required=True, help="Gate id.")
    _orc_gate_resolve.add_argument("--resolution", required=True, help="'approved' or 'denied'.")
    _orc_gate_resolve.add_argument("--note", default="", help="Optional free-text note.")
    _orc_gate_resolve.add_argument("--repo", default="", help="Repo slug (Run dir scope).")
    _orc_gate_resolve.add_argument("--run-dir", default="", help="Explicit Run dir.")

    _orc_gate_list = orch_sub.add_parser(
        "gate-list", help="List every gate (resolved and open) as JSON."
    )
    _orc_gate_list.add_argument("--repo", default="", help="Repo slug (Run dir scope).")
    _orc_gate_list.add_argument("--run-dir", default="", help="Explicit Run dir.")

    _orc_task_create = orch_sub.add_parser(
        "task-create", help="Write the task DAG JSON into the Run dir."
    )
    _orc_task_create.add_argument(
        "--tasks",
        required=True,
        help='JSON: {"tasks": [{"id": "t1", "subject": "...", "depends_on": []}]}',
    )
    _orc_task_create.add_argument("--repo", default="", help="Repo slug (Run dir scope).")
    _orc_task_create.add_argument("--run-dir", default="", help="Explicit Run dir.")

    _orc_task_list = orch_sub.add_parser(
        "task-list", help="Return the task DAG with per-task status."
    )
    _orc_task_list.add_argument("--repo", default="", help="Repo slug (Run dir scope).")
    _orc_task_list.add_argument("--run-dir", default="", help="Explicit Run dir.")

    _orc_task_ready = orch_sub.add_parser(
        "task-dispatch-ready",
        help="List tasks whose dependencies are all settled-and-succeeded.",
    )
    _orc_task_ready.add_argument("--repo", default="", help="Repo slug (Run dir scope).")
    _orc_task_ready.add_argument("--run-dir", default="", help="Explicit Run dir.")

    _orc_task_settle = orch_sub.add_parser(
        "task-settle",
        help="Record one task's outcome (from a worker's .done.json or explicit --outcome).",
    )
    _orc_task_settle.add_argument("--task", required=True, help="Task id to settle.")
    _orc_task_settle.add_argument("--outcome", default="", help="'succeeded' or 'failed' (inferred from signal when omitted).")
    _orc_task_settle.add_argument("--summary", default="", help="Optional one-line summary.")
    _orc_task_settle.add_argument("--repo", default="", help="Repo slug (Run dir scope).")
    _orc_task_settle.add_argument("--run-dir", default="", help="Explicit Run dir.")

    return parser


# ─── Skill-name aliases ────────────────────────────────────────────────

_SUBDIR_ALIASES: dict[str, str] = {
    "implement": "implement",
    "planner": "plan",
    "plan": "plan",
    "execute-plan": "execute",
    "execute": "execute",
    "grill": "plan",
    "grill-me": "plan",
    "debug": "debug",
    "systematic-debugging": "debug",
    "deep-review": "deep-review",
    "deep-clean": "deep-clean",
    "dogfood": "dogfood",
    "issue-worker": "issue",
    "issue": "issue",
    "pr-babysit": "pr-babysit",
}


def _normalize_subdir(subdir: str) -> str:
    """Map a skill-name alias to its canonical per-skill artifact subdir.

    ``plan`` → ``plan``, ``execute-plan`` → ``execute``;
    any other value (already canonical) is returned unchanged.
    """
    return _SUBDIR_ALIASES.get(subdir, subdir)


def _positive_int(value: str) -> int:
    """argparse type for ``--n``: a positive integer (usage error otherwise)."""
    try:
        n = int(value)
    except ValueError:
        raise argparse.ArgumentTypeError(f"invalid int value: {value!r}")
    if n < 1:
        raise argparse.ArgumentTypeError("--n must be a positive integer")
    return n


def _dispatch_host(args: argparse.Namespace) -> int:
    if args.host_cmd == "setup":
        subdir = _normalize_subdir(args.subdir)
        request = HostRequest(action="setup", subdir=subdir)
        result = _call_host(request)
        json.dump(
            {
                "python": result.python,
                "scratch_dir": result.scratch_dir,
                "run_id": result.run_id,
            },
            sys.stdout,
            indent=2,
        )
        sys.stdout.write("\n")
        return 0
    if args.host_cmd == "cleanup":
        request = HostRequest(action="cleanup", paths=args.paths)
        result = _call_host(request)
        if result.failed_count:
            print(
                f"sdc: {result.failed_count} file(s) could not be removed",
                file=sys.stderr,
            )
        return 1 if result.failed_count else 0
    return 2


def _dispatch_memory(args: argparse.Namespace) -> int:
    if args.memory_cmd == "path":
        result = _call_memory(MemoryRequest(action="path"))
        print(result.path)
        return 0
    if args.memory_cmd == "read":
        result = _call_memory(MemoryRequest(action="read"))
        sys.stdout.write(str(result.content))
        if result.content and not result.content.endswith("\n"):
            sys.stdout.write("\n")
        return 0
    if args.memory_cmd == "top":
        result = _call_memory(
            MemoryRequest(action="top", n=args.n, category=args.category or "")
        )
        json.dump(
            {
                "patterns": result.top_patterns,
                "total": result.top_total,
                "exists": result.top_exists,
            },
            sys.stdout,
            indent=2,
        )
        sys.stdout.write("\n")
        return 0
    if args.memory_cmd == "update":
        spec = _read_update_spec(args)
        from memory.src.taxonomy_memory_request import UpdateSpec

        result = _call_memory(
            MemoryRequest(action="update", spec=UpdateSpec(data=spec))
        )
        json.dump(
            {
                "file": result.file,
                "existed_before": result.existed_before,
                "stats": result.stats,
                "total_categories": result.total_categories,
                "total_patterns": result.total_patterns,
                "total_recent_runs": result.total_recent_runs,
            },
            sys.stdout,
            indent=2,
        )
        sys.stdout.write("\n")
        return 0
    return 2


def _dispatch_validate_plan(args: argparse.Namespace) -> int:
    request = PlanRequest(action="validate", path=args.path)
    result = _call_planner(request)
    json.dump(
        {
            "valid": result.valid,
            "pr_count": result.pr_count,
            "levels": result.levels,
            "max_parallelism": result.max_parallelism,
            "linearized_order": result.linearized_order,
            "level_assignments": result.level_assignments,
            "nodes": result.nodes,
            "errors": result.errors,
        },
        sys.stdout,
        indent=2,
    )
    sys.stdout.write("\n")
    return 0 if result.valid and not result.errors else 1


def _dispatch_issue(args: argparse.Namespace) -> int:
    if args.issue_cmd == "scan":
        path = args.path or ""
        request = IssueRequest(action="scan", path=path)
    elif args.issue_cmd == "open":
        request = IssueRequest(action="open", path=args.path)
    else:
        return 2

    result = _call_issue(request)
    if result.payload:
        json.dump(result.payload, sys.stdout, indent=2)
        sys.stdout.write("\n")
    return result.exit_code


def _dispatch_worktree(args: argparse.Namespace) -> int:
    if args.worktree_cmd == "create":
        request = WorktreeRequest(
            action="create",
            name=args.name,
        )
    elif args.worktree_cmd == "rm":
        request = WorktreeRequest(
            action="rm",
            name=args.name,
        )
    elif args.worktree_cmd == "ls":
        request = WorktreeRequest(action="ls", repo=args.repo)
    else:
        return 2

    result = _call_worktree(request)
    if result.payload:
        json.dump(result.payload, sys.stdout, indent=2)
        sys.stdout.write("\n")
    return result.exit_code


def _dispatch_watchlist(args: argparse.Namespace) -> int:
    request = WatchlistRequest(
        action=args.watchlist_cmd,
        name=getattr(args, "name", ""),
        path=getattr(args, "path", ""),
        url=getattr(args, "url", ""),
        branch=getattr(args, "branch", ""),
        ci_yaml=getattr(args, "ci_yaml", ""),
        mergify_yaml=getattr(args, "mergify_yaml", ""),
        release_yaml=getattr(args, "release_yaml", ""),
        repo=getattr(args, "repo", ""),
    )
    result = cast(WatchlistResult, _call_watchlist(request))
    payload: dict = {"action": result.action}
    if result.action == "list":
        payload["repos"] = result.entries
    elif result.action == "remove":
        payload["removed"] = result.removed
    else:
        payload["entry"] = result.entry
    json.dump(payload, sys.stdout, indent=2)
    sys.stdout.write("\n")
    return 0


def _dispatch_orch(args: argparse.Namespace) -> int:
    cmd = args.orch_cmd
    if cmd == "run-create":
        request = OrchRequest(
            action="run-create",
            objective=args.objective,
            repo=args.repo,
        )
    elif cmd == "run-use":
        request = OrchRequest(action="run-use", repo=args.repo)
    elif cmd == "worker-start":
        request = OrchRequest(
            action="worker-start",
            worker=args.worker,
            cli=args.cli,
            spec=args.spec,
            cwd=args.cwd,
            repo=args.repo,
            run_dir=args.run_dir,
            no_session=args.no_session,
            model=args.model,
            extra_args=args.extra_args,
        )
    elif cmd == "worker-show":
        request = OrchRequest(
            action="worker-show",
            worker=args.worker,
            repo=args.repo,
            run_dir=args.run_dir,
        )
    elif cmd == "worker-read":
        request = OrchRequest(
            action="worker-read",
            worker=args.worker,
            tail_lines=args.lines,
            repo=args.repo,
            run_dir=args.run_dir,
        )
    elif cmd == "worker-stop":
        request = OrchRequest(
            action="worker-stop",
            worker=args.worker,
            repo=args.repo,
            run_dir=args.run_dir,
        )
    elif cmd == "worker-wait":
        request = OrchRequest(
            action="worker-wait",
            worker=args.worker,
            timeout_s=args.timeout,
            poll_s=args.poll,
            repo=args.repo,
            run_dir=args.run_dir,
        )
    elif cmd == "worker-teardown":
        request = OrchRequest(
            action="worker-teardown",
            repo=args.repo,
            run_dir=args.run_dir,
        )
    elif cmd == "send":
        request = OrchRequest(
            action="send",
            to=args.to,
            from_agent=args.from_agent,
            mtype=args.type,
            body=args.body,
            payload=args.payload,
            repo=args.repo,
            run_dir=args.run_dir,
        )
    elif cmd == "reply":
        request = OrchRequest(
            action="reply",
            to=args.to,
            from_agent=args.from_agent,
            mtype=args.type,
            body=args.body,
            payload=args.payload,
            repo=args.repo,
            run_dir=args.run_dir,
        )
    elif cmd == "inbox":
        request = OrchRequest(
            action="inbox",
            from_agent=args.from_agent,
            repo=args.repo,
            run_dir=args.run_dir,
        )
    elif cmd == "gate-create":
        request = OrchRequest(
            action="gate-create",
            gate=args.gate,
            subject=args.subject,
            context=args.context,
            repo=args.repo,
            run_dir=args.run_dir,
        )
    elif cmd == "gate-resolve":
        request = OrchRequest(
            action="gate-resolve",
            gate=args.gate,
            resolution=args.resolution,
            note=args.note,
            repo=args.repo,
            run_dir=args.run_dir,
        )
    elif cmd == "gate-list":
        request = OrchRequest(
            action="gate-list",
            repo=args.repo,
            run_dir=args.run_dir,
        )
    elif cmd == "task-create":
        request = OrchRequest(
            action="task-create",
            tasks=args.tasks,
            repo=args.repo,
            run_dir=args.run_dir,
        )
    elif cmd == "task-list":
        request = OrchRequest(
            action="task-list",
            repo=args.repo,
            run_dir=args.run_dir,
        )
    elif cmd == "task-dispatch-ready":
        request = OrchRequest(
            action="task-dispatch-ready",
            repo=args.repo,
            run_dir=args.run_dir,
        )
    elif cmd == "task-settle":
        request = OrchRequest(
            action="task-settle",
            task_id=args.task,
            outcome=args.outcome,
            summary=args.summary,
            repo=args.repo,
            run_dir=args.run_dir,
        )
    else:
        return 2

    result = cast(OrchResult, _call_orch(request))
    if result.payload:
        json.dump(result.payload, sys.stdout, indent=2)
        sys.stdout.write("\n")
    return result.exit_code


def _read_update_spec(args: argparse.Namespace) -> dict:
    """Read the update JSON spec from ``--file`` or stdin."""
    source = args.file if args.file else "stdin"
    if args.file:
        from pathlib import Path

        raw = Path(args.file).read_text(encoding="utf-8")
    else:
        raw = sys.stdin.read()
    if not raw.strip():
        raise SpecError(f"update requires JSON spec on {source}")
    try:
        spec = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise SpecError(f"invalid JSON in {source}: {exc}")
    if not isinstance(spec, dict):
        raise SpecError("update spec must be a JSON object")
    return spec


# ─── Capability dispatch (injected by root) ────────────────────────────

_HOST_AGENT: object | None = None
_MEMORY_CAPABILITY: object | None = None
_PLANNER_CAPABILITY: object | None = None
_ISSUE_AGENT: object | None = None
_WORKTREE_AGENT: object | None = None
_WATCHLIST_AGENT: object | None = None
_ORCH_AGENT: object | None = None


def set_capabilities(
    host: object,
    memory: object,
    planner: object,
    issue: object | None = None,
    worktree: object | None = None,
    watchlist: object | None = None,
    orch: object | None = None,
) -> None:
    """Inject the capability instances. Called by the root entry."""
    global \
        _HOST_AGENT, \
        _MEMORY_CAPABILITY, \
        _PLANNER_CAPABILITY, \
        _ISSUE_AGENT, \
        _WORKTREE_AGENT, \
        _WATCHLIST_AGENT, \
        _ORCH_AGENT
    _HOST_AGENT = host
    _MEMORY_CAPABILITY = memory
    _PLANNER_CAPABILITY = planner
    _ISSUE_AGENT = issue
    _WORKTREE_AGENT = worktree
    _WATCHLIST_AGENT = watchlist
    _ORCH_AGENT = orch


def reset_capabilities() -> None:
    """Clear injected capability instances. Enables isolated test wiring."""
    global \
        _HOST_AGENT, \
        _MEMORY_CAPABILITY, \
        _PLANNER_CAPABILITY, \
        _ISSUE_AGENT, \
        _WORKTREE_AGENT, \
        _WATCHLIST_AGENT, \
        _ORCH_AGENT
    _HOST_AGENT = None
    _MEMORY_CAPABILITY = None
    _PLANNER_CAPABILITY = None
    _ISSUE_AGENT = None
    _WORKTREE_AGENT = None
    _WATCHLIST_AGENT = None
    _ORCH_AGENT = None


def _call_host(request: HostRequest) -> HostResult:
    """Route a host request through the agent orchestrator."""
    if _HOST_AGENT is None:
        raise HostError("host agent not wired; call set_capabilities first")
    return _HOST_AGENT.dispatch(request)


def _call_memory(request: MemoryRequest) -> MemoryResult:
    if _MEMORY_CAPABILITY is None:
        raise MemoryHelperError(
            "memory capability not wired; call set_capabilities first"
        )
    return _MEMORY_CAPABILITY.execute(request)


def _call_planner(request: PlanRequest) -> PlanResult:
    if _PLANNER_CAPABILITY is None:
        raise PlanNotWiredError(
            "planner capability not wired; call set_capabilities first"
        )
    return _PLANNER_CAPABILITY.execute(request)


def _call_issue(request: IssueRequest) -> IssueResult:
    if _ISSUE_AGENT is None:
        raise IssueNotWiredError("issue agent not wired; call set_capabilities first")
    return _ISSUE_AGENT.execute(request)


def _call_worktree(request: WorktreeRequest) -> WorktreeResult:
    if _WORKTREE_AGENT is None:
        raise WorktreeNotWiredError(
            "worktree agent not wired; call set_capabilities first"
        )
    return _WORKTREE_AGENT.execute(request)


def _call_watchlist(
    request: WatchlistRequest,
) -> WatchlistResult:
    if _WATCHLIST_AGENT is None:
        raise WatchlistError("watchlist agent not wired; call set_capabilities first")
    return _WATCHLIST_AGENT.dispatch(request)


def _call_orch(request: OrchRequest) -> OrchResult:
    if _ORCH_AGENT is None:
        raise OrchNotWiredError("orch agent not wired; call set_capabilities first")
    return _ORCH_AGENT.execute(request)


def cmd_sdc(argv: list[str]) -> int:
    """Entry point for ``sdc <subcommand> [flags]``.

    Parses argv, dispatches to the right capability via its contract
    aggregate, and returns the process exit code.
    """
    parser = _build_parser()
    args = parser.parse_args(argv)

    try:
        if args.subcommand == "host":
            return _dispatch_host(args)
        if args.subcommand == "memory":
            return _dispatch_memory(args)
        if args.subcommand == "validate-plan":
            return _dispatch_validate_plan(args)
        if args.subcommand == "issue":
            return _dispatch_issue(args)
        if args.subcommand == "worktree":
            return _dispatch_worktree(args)
        if args.subcommand == "watchlist":
            return _dispatch_watchlist(args)
        if args.subcommand == "orch":
            return _dispatch_orch(args)
        return 2
    except (
        HostError,
        WorkspaceIdError,
        MemoryHelperError,
        MemoryUsageError,
        PlanUsageError,
        PlanNotWiredError,
        IssueUsageError,
        IssueNotWiredError,
    ) as exc:
        print(
            json.dumps({"error": str(exc), "class": type(exc).__name__}),
            file=sys.stderr,
        )
        return exc.exit_code
    except (
        WorktreeError,
        WorktreeUsageError,
        WorktreeSpecError,
        WorktreeNotWiredError,
    ) as exc:
        print(
            json.dumps({"error": str(exc), "class": type(exc).__name__}),
            file=sys.stderr,
        )
        return exc.exit_code
    except (WatchlistUsageError, WatchlistError) as exc:
        print(
            json.dumps({"error": str(exc), "class": type(exc).__name__}),
            file=sys.stderr,
        )
        return exc.exit_code
    except (OrchUsageError, OrchError, OrchNotWiredError) as exc:
        print(
            json.dumps({"error": str(exc), "class": type(exc).__name__}),
            file=sys.stderr,
        )
        return exc.exit_code
    except LockTimeoutError as exc:
        print(
            json.dumps({"error": str(exc), "class": type(exc).__name__}),
            file=sys.stderr,
        )
        return exc.exit_code
    except SpecError as exc:
        print(
            json.dumps({"error": str(exc), "class": type(exc).__name__}),
            file=sys.stderr,
        )
        return exc.exit_code
    except PlanValidationError as exc:
        print(
            json.dumps({"valid": False, "errors": [str(exc)]}, indent=2),
            file=sys.stderr,
        )
        return exc.exit_code
    except PlanParseError as exc:
        print(
            json.dumps({"valid": False, "errors": [str(exc)]}, indent=2),
            file=sys.stderr,
        )
        return exc.exit_code
    except OSError as exc:
        print(
            json.dumps({"error": f"I/O error: {exc}", "class": type(exc).__name__}),
            file=sys.stderr,
        )
        return getattr(exc, "exit_code", 1)
    except KeyboardInterrupt:
        raise
    except (ValueError, KeyError, TypeError) as exc:
        print(
            json.dumps({"error": f"unexpected error: {exc}", "class": type(exc).__name__}),
            file=sys.stderr,
        )
        return 1
