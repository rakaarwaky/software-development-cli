"""CLI surface — command handlers for the ``sdc`` verbs (AES surface layer).

Dispatches ``sdc <subcommand> [flags]`` to the host / memory / planner /
pool capabilities via their contract aggregates. The surface is a thin
translator: argv becomes a request, the capability returns a typed
result, and the surface renders JSON to stdout.

Exit-code contract (primary agent-readable state signal):
  0  success
  1  classified runtime failure (host: not a git repo; memory: I/O error;
     planner: unwired capability ``PlanNotWiredError``; plan DAG invalid
     ``PlanValidationError``; pool: unwired agent ``PoolNotWiredError``,
     unreachable orca CLI ``PoolError``, session failed or unreadable)
  2  usage error (unknown subcommand, missing required arg; plan file
     unreadable ``PlanUsageError``; pool: unknown agent/action
     ``PoolUsageError``; workspace id ``WorkspaceIdError``)
  3  timeout (memory lock ``LockTimeoutError``; pool: polling deadline
     elapsed with the session still running)
  4  memory spec error (malformed JSON on stdin, ``SpecError``); plan
     parse error — missing ``## PR Plan`` section or no entries
     (``PlanParseError``)
"""

from __future__ import annotations

import argparse
import json
import sys
from typing import cast

from shared.src.common.taxonomy_sdc_error import (
    GitError,
    GitNotWiredError,
    GitParseError,
    GitUsageError,
    HostError,
    IssueNotWiredError,
    IssueUsageError,
    LockTimeoutError,
    MemoryHelperError,
    MemoryUsageError,
    PlanNotWiredError,
    PlanParseError,
    PlanUsageError,
    PlanValidationError,
    PoolError,
    PoolNotWiredError,
    PoolUsageError,
    SpecError,
    WorkspaceIdError,
    WorktreeError,
    WorktreeNotWiredError,
    WorktreeSpecError,
    WorktreeUsageError,
)
from shared.src.git.taxonomy_git_request import (
    GitChecksRequest,
    GitChecksResult,
    GitGateRequest,
    GitGateResult,
    GitWatchlistRequest,
    GitWatchlistResult,
)
from shared.src.host.taxonomy_host_request import HostRequest, HostResult
from shared.src.issue.taxonomy_issue_request import IssueRequest, IssueResult
from shared.src.memory.taxonomy_memory_request import MemoryRequest, MemoryResult
from shared.src.planner.taxonomy_planner_request import PlanRequest, PlanResult
from shared.src.pool.taxonomy_pool_request import PoolRequest, PoolResult
from shared.src.worktree.taxonomy_worktree_request import (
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
    host_setup = host_sub.add_parser("setup", help="Create artifact root; print JSON {python, scratch_dir, run_id}.")
    host_setup.add_argument(
        "--subdir",
        required=True,
        choices=["implement", "plan", "planner", "execute", "execute-plan",
                 "grill", "deep-review", "deep-clean", "dogfood", "debug",
                 "issue-worker", "issue", "pr-babysit"],
        help="Per-skill artifact subdir under ~/.agents/develop/<reponame>/ (skill-name aliases accepted).",
    )
    host_cleanup = host_sub.add_parser("cleanup", help="Unlink files; missing paths are ok.")
    host_cleanup.add_argument("paths", nargs="+", help="Files to unlink.")
    host_scratch = host_sub.add_parser("scratch", help="Resolve scratch path for given subdir/run_id.")
    host_scratch.add_argument("--subdir", required=True, help="Per-skill subdir.")
    host_scratch.add_argument("--run-id", default="", help="Run id (8-hex, generated if omitted).")

    # sdc memory <path|read|update|top>
    mem = sub.add_parser("memory", help="Workspace-scoped memory file manager.")
    mem_sub = mem.add_subparsers(dest="memory_cmd", required=True, metavar="<command>")
    mem_sub.add_parser("path", help="Print the memory file path for this workspace.")
    mem_sub.add_parser("read", help="Print the memory file contents (empty if missing).")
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

    # sdc pool <agent> <session-id>
    pool = sub.add_parser(
        "pool",
        help="Poll an agent session running in an Orca terminal (Grok Build).",
    )
    pool_sub = pool.add_subparsers(dest="pool_agent", required=True, metavar="<agent>")
    pool_grok = pool_sub.add_parser(
        "grok",
        help="Poll a Grok Build session until it completes (or probe once).",
    )
    pool_grok.add_argument(
        "session_id",
        help="Orca terminal handle of the Grok Build session to poll.",
    )
    pool_grok.add_argument(
        "--wait",
        action="store_true",
        help="Block until completion, failure, or deadline (default: single probe).",
    )
    pool_grok.add_argument(
        "--deadline-hours",
        type=_positive_int,
        default=2,
        help="Polling deadline in hours for --wait (default: 2).",
    )
    pool_grok.add_argument(
        "--wait-ms",
        type=_positive_int,
        default=15000,
        help="Per-cycle tui-idle wait timeout in ms (default: 15000).",
    )
    pool_grok.add_argument(
        "--idle-confirm",
        type=_positive_int,
        default=2,
        help="Consecutive idle+final-report cycles before declaring done (default: 2).",
    )
    pool_grok.add_argument(
        "--sentinel",
        default="EXECUTE_PLAN_COMPLETE",
        help="Completion sentinel to look for on the rendered screen.",
    )
    pool_grok.add_argument(
        "--tail",
        type=_positive_int,
        default=50,
        help="Screen lines to include in the result tail (default: 50).",
    )
    pool_grok.add_argument(
        "--orca",
        default="",
        help="Orca CLI executable (default: $ORCA_CLI_COMMAND, else orca-ide/orca on PATH).",
    )

    # sdc issue <scan|classify|run|validate|verify|cache|ledger>
    issue = sub.add_parser(
        "issue",
        help="Issue-worker pipeline (spec docs -> GitHub issues).",
    )
    issue_sub = issue.add_subparsers(dest="issue_cmd", required=True, metavar="<command>")

    def _add_common_issue_args(p: argparse.ArgumentParser) -> None:
        p.add_argument("--repo-root", default="", help="Absolute path to the AES repo (default: cwd).")
        p.add_argument("--discovery", default="", help="Discovery JSON (feature_schema).")
        p.add_argument("--out", default="", help="Write JSON here; default: stdout.")

    issue_scan = issue_sub.add_parser("scan", help="Parse AES spec docs into ScanOutput JSON.")
    _add_common_issue_args(issue_scan)
    issue_scan.add_argument("--features", nargs="*", default=None, help="Feature names to scan (default: all).")

    issue_classify = issue_sub.add_parser("classify", help="Classify ScanOutput rows deterministically.")
    _add_common_issue_args(issue_classify)
    issue_classify.add_argument("--scan-out", required=True, help="scan output JSON.")
    issue_classify.add_argument("--classify-out", default="", help="Write classified JSON here.")
    issue_classify.add_argument("--trust-mode", choices=["no-trust", "trust"], default="no-trust")
    issue_classify.add_argument("--today", default="", help="YYYY-MM-DD staleness reference date (tests).")

    issue_run = issue_sub.add_parser("run", help="Drive scan -> classify -> issues -> ledger + report -> validate.")
    _add_common_issue_args(issue_run)
    issue_run.add_argument("trust_mode", nargs="?", choices=["no-trust", "trust"], default="no-trust")
    issue_run.add_argument("--dry-run", action="store_true", help="Print would-be issues without calling gh.")
    issue_run.add_argument("--scan-out", default="", help=argparse.SUPPRESS)
    issue_run.add_argument("--classify-out", default="", help=argparse.SUPPRESS)
    issue_run.add_argument("--ledger", default="", help=argparse.SUPPRESS)
    issue_run.add_argument("--report", default="", help=argparse.SUPPRESS)

    issue_validate = issue_sub.add_parser("validate", help="Run post-run invariant checks over ledger + report.")
    issue_validate.add_argument("--repo-root", default="", help="Absolute path to the AES repo (default: cwd).")
    issue_validate.add_argument("--ledger", default="", help="Path to the ledger JSONL.")
    issue_validate.add_argument("--report", default="", help="Run-report JSON artifact.")
    issue_validate.add_argument("--gh", action="store_true", help="Enable the network liveness check.")
    issue_validate.add_argument("--out", default="", help="Write the validate report JSON here.")

    issue_verify = issue_sub.add_parser("verify", help="Zero-trust Done-row verification.")
    issue_verify.add_argument("--repo-root", default="", help="Absolute path to the AES repo.")
    issue_verify.add_argument("--scan-out", required=True, help="scan output JSON.")
    issue_verify.add_argument("--classify-out", default="", help="classify output JSON to merge verdicts into.")
    issue_verify.add_argument("--out", default="", help="Write the verdict JSON here; default: stdout.")

    issue_cache = issue_sub.add_parser("cache", help="Compute the extended feature_schema with per-doc cache flags.")
    _add_common_issue_args(issue_cache)
    issue_cache.add_argument("--refresh", action="store_true", help="Rewrite the cache and emit.")

    issue_ledger = issue_sub.add_parser("ledger", help="Read the ledger back and run the invariant engine.")
    issue_ledger.add_argument("--repo-root", default="", help="Absolute path to the AES repo (default: cwd).")
    issue_ledger.add_argument("--ledger", required=True, help="Path to the ledger JSONL.")
    issue_ledger.add_argument("--out", default="", help="Write the ledger report JSON here.")

    # sdc worktree <create|rm|ls|ensure|git-cwd>
    wt = sub.add_parser(
        "worktree",
        help="Native git worktree manager (Orca replacement); JSON manifest under ~/develop.",
    )
    wt_sub = wt.add_subparsers(dest="worktree_cmd", required=True, metavar="<command>")

    wt_create = wt_sub.add_parser(
        "create", help="Create a git worktree and persist its manifest."
    )
    wt_create.add_argument("--repo", default="", help="Repo slug (default: current git repo).")
    wt_create.add_argument("--name", required=True, help="Worktree name (manifest id).")
    wt_create.add_argument("--base-branch", default="", help="Base branch to branch from.")
    wt_create.add_argument("--branch", default="", help="Branch to check out (default: name).")
    wt_create.add_argument("--parent", default="", help="Parent worktree id.")
    wt_create.add_argument("--no-parent", action="store_true", help="Do not record a parent.")
    wt_create.add_argument("--force", action="store_true", help="Force git worktree add.")

    wt_rm = wt_sub.add_parser("rm", help="Remove a git worktree and its manifest.")
    wt_rm.add_argument("--worktree-id", required=True, help="Manifest name/id to remove.")
    wt_rm.add_argument("--repo", default="", help="Repo slug (default: derived).")
    wt_rm.add_argument("--force", action="store_true", help="Force git worktree remove.")

    wt_ls = wt_sub.add_parser("ls", help="List worktree manifests as JSON.")
    wt_ls.add_argument("--repo", default="", help="Restrict to one repo slug.")
    wt_ls.add_argument("--json", action="store_true", help="Emit JSON (default).")

    wt_ensure = wt_sub.add_parser(
        "ensure", help="Create the worktree if its manifest is missing; else return it."
    )
    wt_ensure.add_argument("--repo", default="", help="Repo slug (default: current git repo).")
    wt_ensure.add_argument("--name", required=True, help="Worktree name (manifest id).")
    wt_ensure.add_argument("--base-branch", default="", help="Base branch to branch from.")

    wt_sub.add_parser(
        "git-cwd", help="Probe the current git working tree (toplevel/repo/branch)."
    )

    # sdc git <watchlist|checks|gate>
    git = sub.add_parser("git", help="Repo/GitHub awareness (watchlist, checks, gate).")
    git_sub = git.add_subparsers(dest="git_cmd", required=True, metavar="<command>")
    git_wl = git_sub.add_parser(
        "watchlist", help="list | get | add | remove against ~/develop/repo.json."
    )
    git_wl.add_argument("watchlist", choices=["list", "get", "add", "remove"])
    git_wl.add_argument("--owner", default="", help="Repo owner (get/add/remove).")
    git_wl.add_argument("--name", default="", help="Repo name (get/add/remove).")
    git_wl.add_argument("--path", default="", help="Repo path (add).")
    git_wl.add_argument("--base-branch", default="", help="Base branch (add).")
    git_checks = git_sub.add_parser(
        "checks", help="gh pr checks with a green/red/pending verdict."
    )
    git_checks.add_argument("--pr", type=_positive_int, required=True)
    git_checks.add_argument("--repo", default="", help="owner/repo pin.")
    git_gate = git_sub.add_parser("gate", help="Author gate (exit 0 when in scope).")
    git_gate.add_argument("--pr", type=_positive_int, required=True)
    git_gate.add_argument("--repo", default="", help="owner/repo pin.")
    git_gate.add_argument("--draft", action="store_true")
    git_gate.add_argument("--author", default="", help="Expected author login.")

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
            print(f"sdc: {result.failed_count} file(s) could not be removed", file=sys.stderr)
        return 1 if result.failed_count else 0
    if args.host_cmd == "scratch":
        request = HostRequest(action="scratch", subdir=_normalize_subdir(args.subdir))
        result = _call_host(request)
        json.dump({"path": result.scratch_dir, "run_id": result.run_id}, sys.stdout, indent=2)
        sys.stdout.write("\n")
        return 0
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
        from shared.src.memory.taxonomy_memory_request import UpdateSpec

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


def _dispatch_pool(args: argparse.Namespace) -> int:
    request = PoolRequest(
        action="poll",
        agent="grok",
        session_id=args.session_id,
        wait=args.wait,
        deadline_hours=args.deadline_hours,
        wait_ms=args.wait_ms,
        idle_confirm=args.idle_confirm,
        sentinel=args.sentinel,
        tail=args.tail,
        orca=args.orca or "",
    )
    result = _call_pool(request)
    json.dump(
        {
            "session": result.session,
            "status": result.status,
            "sentinel": result.sentinel,
            "final_report": result.final_report,
            "terminal_status": result.terminal_status,
            "timed_out": result.timed_out,
            "cycles": result.cycles,
            "cli_errors": result.cli_errors,
            "tail": result.tail,
        },
        sys.stdout,
        indent=2,
    )
    sys.stdout.write("\n")
    if result.status == "failed":
        return 1
    if result.timed_out:
        return 3
    if result.status == "unknown":
        return 1
    return 0


def _dispatch_issue(args: argparse.Namespace) -> int:
    if args.issue_cmd == "scan":
        request = IssueRequest(
            action="scan",
            repo_root=args.repo_root,
            discovery=args.discovery,
            features=args.features or [],
            out=args.out,
        )
    elif args.issue_cmd == "classify":
        request = IssueRequest(
            action="classify",
            scan_out=args.scan_out,
            classify_out=args.classify_out,
            trust_mode=args.trust_mode,
            today=args.today,
            out=args.out,
        )
    elif args.issue_cmd == "run":
        request = IssueRequest(
            action="run",
            repo_root=args.repo_root,
            discovery=args.discovery,
            scan_out=args.scan_out,
            classify_out=args.classify_out,
            trust_mode=args.trust_mode,
            dry_run=args.dry_run,
            ledger=args.ledger,
            report=args.report,
        )
    elif args.issue_cmd == "validate":
        request = IssueRequest(
            action="validate",
            repo_root=args.repo_root,
            ledger=args.ledger,
            report=args.report,
            gh=args.gh,
            out=args.out,
        )
    elif args.issue_cmd == "verify":
        request = IssueRequest(
            action="verify",
            repo_root=args.repo_root,
            scan_out=args.scan_out,
            classify_out=args.classify_out,
            out=args.out,
        )
    elif args.issue_cmd == "cache":
        request = IssueRequest(
            action="cache",
            repo_root=args.repo_root,
            discovery=args.discovery,
            out=args.out,
            refresh=args.refresh,
        )
    elif args.issue_cmd == "ledger":
        request = IssueRequest(
            action="ledger",
            repo_root=args.repo_root,
            ledger=args.ledger,
            out=args.out,
        )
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
            repo=args.repo,
            name=args.name,
            base_branch=args.base_branch,
            branch=args.branch,
            parent=args.parent,
            no_parent=args.no_parent,
            force=args.force,
        )
    elif args.worktree_cmd == "rm":
        request = WorktreeRequest(
            action="rm",
            repo=args.repo,
            worktree_id=args.worktree_id,
            force=args.force,
        )
    elif args.worktree_cmd == "ls":
        request = WorktreeRequest(action="ls", repo=args.repo, json=args.json)
    elif args.worktree_cmd == "ensure":
        request = WorktreeRequest(
            action="ensure",
            repo=args.repo,
            name=args.name,
            base_branch=args.base_branch,
        )
    elif args.worktree_cmd == "git-cwd":
        request = WorktreeRequest(action="git-cwd")
    else:
        return 2

    result = _call_worktree(request)
    if result.payload:
        json.dump(result.payload, sys.stdout, indent=2)
        sys.stdout.write("\n")
    return result.exit_code


def _dispatch_git(args: argparse.Namespace) -> int:
    if args.git_cmd == "watchlist":
        request = GitWatchlistRequest(
            action=args.watchlist,
            owner=args.owner,
            name=args.name,
            path=args.path,
            base_branch=args.base_branch,
        )
        result = cast(GitWatchlistResult, _call_git(request))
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
    if args.git_cmd == "checks":
        result = cast(
            GitChecksResult,
            _call_git(GitChecksRequest(pr=args.pr, repo=args.repo or "")),
        )
        json.dump(
            {
                "state": result.state,
                "green": result.green,
                "rollup": result.rollup,
                "per_check": result.per_check,
            },
            sys.stdout,
            indent=None,
            separators=(",", ":"),
        )
        sys.stdout.write("\n")
        if result.state == "red":
            return 1
        if result.state == "pending":
            return 1
        return 0
    if args.git_cmd == "gate":
        result = cast(
            GitGateResult,
            _call_git(
                GitGateRequest(
                    pr=args.pr,
                    repo=args.repo or "",
                    draft=args.draft,
                    author=args.author or "",
                )
            ),
        )
        if result.ok:
            sys.stdout.write(f"OK: author={result.author}\n")
            return 0
        sys.stdout.write(f"REFUSED: {result.reason}\n")
        return 1
    return 2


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
_POOL_AGENT: object | None = None
_ISSUE_AGENT: object | None = None
_WORKTREE_AGENT: object | None = None
_GIT_AGENT: object | None = None


def set_capabilities(
    host: object,
    memory: object,
    planner: object,
    pool: object | None = None,
    issue: object | None = None,
    worktree: object | None = None,
    git: object | None = None,
) -> None:
    """Inject the capability instances. Called by the root entry."""
    global _HOST_AGENT, _MEMORY_CAPABILITY, _PLANNER_CAPABILITY, _POOL_AGENT, _ISSUE_AGENT, _WORKTREE_AGENT, _GIT_AGENT
    _HOST_AGENT = host
    _MEMORY_CAPABILITY = memory
    _PLANNER_CAPABILITY = planner
    _POOL_AGENT = pool
    _ISSUE_AGENT = issue
    _WORKTREE_AGENT = worktree
    _GIT_AGENT = git


def reset_capabilities() -> None:
    """Clear injected capability instances. Enables isolated test wiring."""
    global _HOST_AGENT, _MEMORY_CAPABILITY, _PLANNER_CAPABILITY, _POOL_AGENT, _ISSUE_AGENT, _WORKTREE_AGENT, _GIT_AGENT
    _HOST_AGENT = None
    _MEMORY_CAPABILITY = None
    _PLANNER_CAPABILITY = None
    _POOL_AGENT = None
    _ISSUE_AGENT = None
    _WORKTREE_AGENT = None
    _GIT_AGENT = None


def _call_host(request: HostRequest) -> HostResult:
    """Route a host request through the agent orchestrator."""
    if _HOST_AGENT is None:
        raise HostError("host agent not wired; call set_capabilities first")
    return _HOST_AGENT.dispatch(request)


def _call_memory(request: MemoryRequest) -> MemoryResult:
    if _MEMORY_CAPABILITY is None:
        raise MemoryHelperError("memory capability not wired; call set_capabilities first")
    return _MEMORY_CAPABILITY.execute(request)


def _call_planner(request: PlanRequest) -> PlanResult:
    if _PLANNER_CAPABILITY is None:
        raise PlanNotWiredError(
            "planner capability not wired; call set_capabilities first"
        )
    return _PLANNER_CAPABILITY.execute(request)


def _call_pool(request: PoolRequest) -> PoolResult:
    if _POOL_AGENT is None:
        raise PoolNotWiredError(
            "pool agent not wired; call set_capabilities first"
        )
    return _POOL_AGENT.execute(request)


def _call_issue(request: IssueRequest) -> IssueResult:
    if _ISSUE_AGENT is None:
        raise IssueNotWiredError(
            "issue agent not wired; call set_capabilities first"
        )
    return _ISSUE_AGENT.execute(request)


def _call_worktree(request: WorktreeRequest) -> WorktreeResult:
    if _WORKTREE_AGENT is None:
        raise WorktreeNotWiredError(
            "worktree agent not wired; call set_capabilities first"
        )
    return _WORKTREE_AGENT.execute(request)
def _call_git(
    request: GitWatchlistRequest | GitChecksRequest | GitGateRequest,
) -> GitWatchlistResult | GitChecksResult | GitGateResult:
    if _GIT_AGENT is None:
        raise GitNotWiredError(
            "git agent not wired; call set_capabilities first"
        )
    return _GIT_AGENT.dispatch(request)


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
        if args.subcommand == "pool":
            return _dispatch_pool(args)
        if args.subcommand == "issue":
            return _dispatch_issue(args)
        if args.subcommand == "worktree":
            return _dispatch_worktree(args)
        if args.subcommand == "git":
            return _dispatch_git(args)
        return 2
    except (
        HostError,
        WorkspaceIdError,
        MemoryHelperError,
        MemoryUsageError,
        PlanUsageError,
        PlanNotWiredError,
        PoolUsageError,
        PoolNotWiredError,
        PoolError,
        IssueUsageError,
        IssueNotWiredError,
    ) as exc:
        print(f"sdc: {exc}", file=sys.stderr)
        return exc.exit_code
    except (WorktreeError, WorktreeUsageError, WorktreeSpecError, WorktreeNotWiredError) as exc:
        print(
            json.dumps(
                {"error": str(exc), "class": type(exc).__name__},
                indent=2,
            ),
            file=sys.stderr,
        )
        return exc.exit_code
    except (GitUsageError, GitNotWiredError, GitError, GitParseError) as exc:
        print(
            json.dumps(
                {"error": str(exc), "class": type(exc).__name__},
                indent=None,
                separators=(",", ":"),
            ),
            file=sys.stderr,
        )
        return exc.exit_code
    except LockTimeoutError as exc:
        print(f"sdc: {exc}", file=sys.stderr)
        return exc.exit_code
    except SpecError as exc:
        print(f"sdc: {exc}", file=sys.stderr)
        return exc.exit_code
    except PlanValidationError as exc:
        print(json.dumps({"valid": False, "errors": [str(exc)]}, indent=2), file=sys.stderr)
        return exc.exit_code
    except PlanParseError as exc:
        print(json.dumps({"valid": False, "errors": [str(exc)]}, indent=2), file=sys.stderr)
        return exc.exit_code
    except OSError as exc:
        print(f"sdc: I/O error: {exc}", file=sys.stderr)
        return getattr(exc, "exit_code", 1)
    except KeyboardInterrupt:
        raise
    except (ValueError, KeyError, TypeError) as exc:
        print(f"sdc: unexpected error: {exc}", file=sys.stderr)
        return 1