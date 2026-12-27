"""Shared-kernel error types for the sdc domain (AES common taxonomy).

Every sdc subcommand raises a subclass of ``SdcError`` for classified
failures. The CLI surface catches these, prints ``sdc <sub>: <msg>`` to
stderr, and exits with the subclass's ``exit_code`` so the agent gets a
stable machine-readable signal.
"""

from __future__ import annotations


class SdcError(Exception):
    """Base exception type for the sdc module."""

    exit_code: int = 1


class WorkspaceIdError(SdcError):
    """Raised when no usable workspace id can be derived."""

    exit_code = 2


class LockTimeoutError(SdcError):
    """Raised when an exclusive lock can't be acquired within the deadline."""

    exit_code = 3


class SpecError(SdcError):
    """Raised when stdin JSON is missing, malformed, or fails validation."""

    exit_code = 4


class MemoryHelperError(SdcError):
    """Raised when the memory helper can't open its lock file or classify an I/O error."""

    exit_code = 1


class MemoryUsageError(SdcError):
    """Raised when ``sdc memory`` receives an invalid flag or argument.

    Reserved for caller-side usage errors (for example ``top --n`` with a
    non-positive value) that warrant exit code 2, distinct from
    ``SpecError`` (exit 4) for malformed update specs.
    """

    exit_code = 2


class HostError(SdcError):
    """Raised when the host helper can't resolve the artifact root."""

    exit_code = 1


class PlanValidationError(SdcError):
    """Raised when the PR Plan DAG is invalid or the document is malformed."""

    exit_code = 1


class PlanParseError(SdcError):
    """Raised when the PR Plan document cannot be parsed (missing section, no entries)."""

    exit_code = 4


class PlanUsageError(SdcError):
    """Raised when validate-plan receives a bad argv or unreadable file."""

    exit_code = 2


class PlanNotWiredError(SdcError):
    """Raised when the planner capability has not been wired into the surface.

    This is a runtime failure (exit code 1), not a usage error, so it uses
    its own exit code rather than mutating a ``PlanUsageError`` instance.
    """

    exit_code = 1


class IssueError(SdcError):
    """Raised when the issue capability hits a classified runtime failure."""

    exit_code = 1


class IssueUsageError(SdcError):
    """Raised when the issue capability receives an unknown action or flag."""

    exit_code = 2


class IssueNotWiredError(SdcError):
    """Raised when the issue capability has not been wired into the surface."""

    exit_code = 1


class WorktreeError(SdcError):
    """Raised when the worktree capability hits a classified runtime failure.

    Covers a git worktree subprocess failure, a manifest read/write error,
    and a worktree that is not wired into the surface.
    """

    exit_code = 1


class WorktreeUsageError(SdcError):
    """Raised when the worktree capability receives an unknown action/flag,
    or an object (manifest) that does not exist."""

    exit_code = 2


class WorktreeSpecError(SdcError):
    """Raised when a worktree manifest is missing, malformed, or fails validation."""

    exit_code = 4


class WorktreeNotWiredError(SdcError):
    """Raised when the worktree capability has not been wired into the surface."""

    exit_code = 1


class GhRateLimited(Exception):
    """gh returned 403/429 with a retryable rate-limit header."""


class GhAuthError(Exception):
    """gh returned a permanent auth failure (401, bad token)."""


class WatchlistError(SdcError):
    """Raised when a watchlist capability hits a classified runtime failure.

    Covers an unreadable/invalid ``repo.json`` watchlist.
    """

    exit_code = 1


class WatchlistUsageError(SdcError):
    """Raised when ``sdc watchlist`` receives an unknown action or bad argument."""

    exit_code = 2


class OrchError(SdcError):
    """Raised when the orch capability hits a classified runtime failure.

    Covers a missing/unreadable Run directory, a worker that cannot be
    launched, a stuck worker that will not settle, and a mailbox or gate
    file that is malformed.
    """

    exit_code = 1


class OrchUsageError(SdcError):
    """Raised when ``sdc orch`` receives an unknown action or a bad argument."""

    exit_code = 2


class OrchNotWiredError(SdcError):
    """Raised when the orch capability has not been wired into the surface.

    This is a runtime failure (exit code 1), not a usage error, so it
    uses its own exit code rather than mutating an ``OrchUsageError``.
    """

    exit_code = 1
