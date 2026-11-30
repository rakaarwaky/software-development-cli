"""GitHub PR gate capability (AES gate layer).

Implements IGitGhGateProtocol: wraps ``gh pr view <n> -R <repo> --json author[,isDraft]``
into an author/merge verdict.
"""

from __future__ import annotations

import json

from shared.src.common.taxonomy_sdc_error import GitError, GitParseError
from shared.src.git.contract_git_protocol import IGitGhGateProtocol
from shared.src.git.taxonomy_git_constant import DEFAULT_GATE_AUTHOR
from shared.src.git.taxonomy_git_request import GitGateRequest, GitGateResult
from shared.src.git.utility_git_helper import gh_run, strip_ansi

# ─── Block 1: Module Declaration ──────────────────────────────────────


class CapabilitiesGitGate(IGitGhGateProtocol):
    """Gate protocol capability.

    Wraps ``gh pr view`` into an author/merge verdict.
    """

    def __init__(self, runner=gh_run) -> None:
        self._runner = runner

    # ─── Block 2: Module Contract ──────────────────────────────────────

    def gate(self, request: GitGateRequest) -> GitGateResult:
        result = self._runner(self._gate_args(request))
        if result.returncode != 0:
            raise GitError(f"git: gh pr view failed: {result.stderr.strip() or result.returncode}")
        raw = strip_ansi(result.stdout.strip())
        if not raw:
            return GitGateResult(ok=False, reason="no PR data")
        try:
            data = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise GitParseError(f"git: could not parse gh pr view output: {exc}")
        return self._gate_verdict(data, request)

    @staticmethod
    def _gate_args(request: GitGateRequest) -> list[str]:
        args = ["pr", "view", str(request.pr)]
        if request.repo:
            args += ["-R", request.repo]
        fields = "author,isDraft" if request.draft else "author"
        args += ["--json", fields]
        return args

    @staticmethod
    def _gate_verdict(data: dict, request: GitGateRequest) -> GitGateResult:
        expected = request.author or DEFAULT_GATE_AUTHOR
        author = (data.get("author") or {}).get("login", "")
        if author != expected:
            return GitGateResult(ok=False, author=author, reason=f"author={author}")
        if request.draft and not data.get("isDraft", False):
            return GitGateResult(
                ok=False, author=author, reason=f"PR {request.pr} is not a draft"
            )
        return GitGateResult(ok=True, author=author)

    # ─── Block 3: Module Helpers ───────────────────────────────────────

    def __repr__(self) -> str:
        return "CapabilitiesGitGate()"
