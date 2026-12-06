"""Git worktree capability (AES capabilities layer).

Implements IWorktreeGitProtocol: wraps the stdlib ``git worktree
add/remove/list --porcelain`` subprocess calls. No Orca binary required.
"""

from __future__ import annotations

import subprocess

from shared.src.taxonomy_sdc_constant import WORKTREE_GIT_TIMEOUT_SECONDS
from shared.src.taxonomy_sdc_error import WorktreeError
from shared.src.utility_sdc_common import run_git
from worktree.src.contract_worktree_protocol import IWorktreeGitProtocol
from worktree.src.taxonomy_worktree_request import (
    WorktreeRequest,
    WorktreeResult,
)
from worktree.src.utility_worktree_helper import parse_porcelain

# ─── Block 1: Module Declaration ───────────────────────────────────────


class CapabilitiesWorktreeGit(IWorktreeGitProtocol):
    """Git worktree subprocess capability."""

    def __init__(self) -> None:
        pass

    # ─── Block 2: Module Contract ──────────────────────────────────────

    def add(self, request: WorktreeRequest) -> WorktreeResult:
        self._git_worktree_add(
            request.path,
            branch=request.branch,
            base_branch=request.base_branch,
            force=request.force,
        )
        return WorktreeResult(payload={"path": request.path}, exit_code=0)

    def remove(self, request: WorktreeRequest) -> WorktreeResult:
        # A bare ``git worktree remove`` (no --force) refuses to remove a
        # dirty worktree; only an explicit force=True passes --force.
        self._git_worktree_remove(request.path, force=request.force)
        return WorktreeResult(payload={"path": request.path}, exit_code=0)

    def list_worktrees(self) -> WorktreeResult:
        entries = self._git_worktree_list()
        return WorktreeResult(
            payload={"worktrees": entries, "count": len(entries)},
            exit_code=0,
        )

    # ─── Block 3: Module Helpers ───────────────────────────────────────

    @staticmethod
    def _run_git_checked(args: list[str], label: str) -> subprocess.CompletedProcess[str]:
        try:
            result = run_git(args, timeout=WORKTREE_GIT_TIMEOUT_SECONDS)
        except FileNotFoundError:
            raise WorktreeError("worktree: git executable not found on PATH")
        except subprocess.TimeoutExpired:
            raise WorktreeError("worktree: git command timed out")
        except OSError as exc:
            raise WorktreeError(f"worktree: git command failed: {exc}")
        if result.returncode != 0:
            detail = (result.stderr or result.stdout).strip()
            raise WorktreeError(f"worktree: {label} failed: {detail}")
        return result

    @classmethod
    def _git_worktree_add(
        cls,
        path: str,
        branch: str = "",
        base_branch: str = "",
        force: bool = False,
    ) -> None:
        args = ["worktree", "add"]
        if force:
            args.append("--force")
        if branch:
            args += ["-b", branch, path]
            if base_branch:
                args.append(base_branch)
        else:
            args.append(path)
            if base_branch:
                args.append(base_branch)
        cls._run_git_checked(args, "git worktree add")

    @classmethod
    def _git_worktree_remove(cls, path: str, force: bool = False) -> None:
        args = ["worktree", "remove"]
        if force:
            args.append("--force")
        args.append(path)
        cls._run_git_checked(args, "git worktree remove")

    @classmethod
    def _git_worktree_list(cls) -> list[dict[str, str]]:
        result = cls._run_git_checked(["worktree", "list", "--porcelain"], "git worktree list")
        return parse_porcelain(result.stdout)

    def __repr__(self) -> str:
        return "CapabilitiesWorktreeGit()"
