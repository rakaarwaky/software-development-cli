"""Worktree-domain aggregate contract (AES contract layer, ABC trait).

Single entry point for the worktree agent orchestrator: dispatch a
``WorktreeRequest`` to the right worktree capability by action. The
surface calls ``execute`` with a ``WorktreeRequest`` and gets a
``WorktreeResult`` back.
"""

from __future__ import annotations

from abc import ABC, abstractmethod

from shared.src.worktree.taxonomy_worktree_request import (
    WorktreeRequest,
    WorktreeResult,
)


class IWorktreeAggregate(ABC):
    """Single entry point over the worktree agent orchestrator."""

    @abstractmethod
    def execute(self, request: WorktreeRequest) -> WorktreeResult:
        """Route the worktree request to the correct capability by action."""
        ...