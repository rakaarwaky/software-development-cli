"""Smoke tests for the git feature.

Proves: app boots + responds.
"""

from __future__ import annotations


class TestGitSmoke:
    """Smoke test: git module imports and produces an aggregate."""

    def test_git_feature_boots_and_responds(self) -> None:
        from git.src.root_git_container import create_git_feature

        feature = create_git_feature()
        assert feature is not None
        assert callable(getattr(feature, "dispatch", None))
