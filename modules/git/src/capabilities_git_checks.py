"""GitHub PR checks capability (AES checks layer).

Implements IGitGhChecksProtocol: wraps ``gh pr view <n> -R <repo> --json statusCheckRollup``
into a green/red/pending verdict.
"""

from __future__ import annotations

import json

from shared.src.common.taxonomy_sdc_error import GitError, GitParseError
from shared.src.git.contract_git_protocol import IGitGhChecksProtocol
from shared.src.git.taxonomy_git_constant import (
    GIT_CHECK_GREEN,
    GIT_CHECK_PENDING,
    GIT_CHECK_RED,
    GREEN_CONCLUSIONS,
    PENDING_STATUSES,
)
from shared.src.git.taxonomy_git_request import GitChecksRequest, GitChecksResult
from shared.src.git.utility_git_helper import gh_run, strip_ansi

# ─── Block 1: Module Declaration ──────────────────────────────────────


class CapabilitiesGitChecks(IGitGhChecksProtocol):
    """Checks protocol capability.

    Checks PR status via ``gh pr checks`` and returns a verdicts (green/red/pending).
    """

    def __init__(self, runner=gh_run) -> None:
        self._runner = runner

    # ─── Block 2: Module Contract ──────────────────────────────────────

    def checks(self, request: GitChecksRequest) -> GitChecksResult:
        result = self._runner(self._checks_args(request))
        if result.returncode != 0:
            raise GitError(f"git: gh pr checks failed: {result.stderr.strip() or result.returncode}")
        raw = strip_ansi(result.stdout.strip())
        if not raw:
            return GitChecksResult(state=GIT_CHECK_RED, green=False)
        try:
            data = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise GitParseError(f"git: could not parse gh checks output: {exc}")
        return self._verdict(data.get("statusCheckRollup") or [])

    @staticmethod
    def _checks_args(request: GitChecksRequest) -> list[str]:
        args = ["pr", "view", str(request.pr)]
        if request.repo:
            args += ["-R", request.repo]
        args += ["--json", "statusCheckRollup"]
        return args

    @staticmethod
    def _verdict(rollup: list) -> GitChecksResult:
        bad: list = []
        pending: list = []
        for entry in rollup:
            status = (entry.get("status") or "").upper()
            conclusion = (entry.get("conclusion") or "").upper()
            if status in PENDING_STATUSES:
                pending.append(entry)
            elif conclusion not in GREEN_CONCLUSIONS:
                bad.append(entry)
        if bad:
            state = GIT_CHECK_RED
        elif pending:
            state = GIT_CHECK_PENDING
        else:
            state = GIT_CHECK_GREEN
        return GitChecksResult(
            state=state,
            green=state == GIT_CHECK_GREEN,
            rollup=rollup,
            per_check=bad + pending,
        )

    # ─── Block 3: Module Helpers ───────────────────────────────────────

    def __repr__(self) -> str:
        return "CapabilitiesGitChecks()"