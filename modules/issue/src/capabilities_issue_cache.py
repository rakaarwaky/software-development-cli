"""Issue cache capability (AES capabilities layer).

Implements IIssueCacheProtocol: thin wrapper over the shared
``utility_issue_cache`` utility. An explicit ``cache`` call always
refreshes the XDG cache with the current content hashes; the discovery
JSON is auto-derived from the repo root.
"""

from __future__ import annotations

from issue.src.contract_issue_protocol import IIssueCacheProtocol
from issue.src.taxonomy_issue_request import IssueRequest, IssueResult
from issue.src.utility_issue_cache import check
from issue.src.utility_issue_helper import resolve_issue_context

# ─── Block 1: Module Declaration ───────────────────────────────────────


class CapabilitiesIssueCache(IIssueCacheProtocol):
    """Cache capability."""

    # ─── Block 2: Module Contract ──────────────────────────────────────

    def cache(self, request: IssueRequest) -> IssueResult:
        ctx = resolve_issue_context(request.path)
        result = check(
            ctx.repo_root,
            ctx.discovery,
            refresh=True,
        )
        return IssueResult(payload=result, exit_code=0)

    # ─── Block 3: Module Helpers ───────────────────────────────────────

    def __repr__(self) -> str:
        return "CapabilitiesIssueCache()"


def main(argv: list[str] | None = None) -> int:
    """CLI entry for the cache step (used by tests and direct runs)."""
    import argparse

    parser = argparse.ArgumentParser(prog="cache.py")
    parser.add_argument("--repo-root", default=None)
    args = parser.parse_args(argv)

    cap = CapabilitiesIssueCache()
    result = cap.cache(IssueRequest(action="cache", path=args.repo_root or ""))
    return result.exit_code
