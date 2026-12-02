"""Shared-kernel constants for the git domain (AES taxonomy layer).

Policy constants for the repo/GitHub-awareness feature: valid watchlist
actions and the green/red/pending check states. Compile-time literals
only (AES401).
"""

from __future__ import annotations

from typing import Final

#: Valid ``sdc git watchlist`` actions.
VALID_WATCHLIST_ACTIONS: Final = ("list", "get", "add", "remove")

#: Check verdict states reported by ``GitChecksResult.state``.
GIT_CHECK_GREEN: Final = "green"
GIT_CHECK_RED: Final = "red"
GIT_CHECK_PENDING: Final = "pending"

#: ``statusCheckRollup`` conclusions that count as passing.
GREEN_CONCLUSIONS: Final = frozenset({"SUCCESS", "NEUTRAL", "SKIPPED"})

#: ``statusCheckRollup`` statuses that mean a check is still running.
PENDING_STATUSES: Final = frozenset({"QUEUED", "IN_PROGRESS"})

#: Default expected PR author login for the author gate.
DEFAULT_GATE_AUTHOR: Final = "rakaarwaky"
