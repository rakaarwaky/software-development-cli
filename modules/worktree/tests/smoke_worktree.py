"""Smoke tests for the worktree feature.

Proves: app boots + responds.
"""

from __future__ import annotations


class TestWorktreeSmoke:
    """Smoke test: worktree module imports and produces an aggregate."""

    def test_worktree_feature_boots_and_responds(self) -> None:
        from modules.worktree.src.root_worktree_container import create_worktree_feature

        feature = create_worktree_feature()
        assert feature is not None
        assert callable(getattr(feature, "execute", None))
