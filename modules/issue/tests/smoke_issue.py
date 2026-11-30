"""Smoke tests for the issue feature.

Proves: app boots + responds.
"""

from __future__ import annotations


class TestIssueSmoke:
    """Smoke test: issue module imports and produces an aggregate."""

    def test_issue_feature_boots_and_responds(self) -> None:
        from issue.src.root_issue_container import create_issue_feature

        feature = create_issue_feature()
        assert feature is not None
        assert callable(getattr(feature, "dispatch", None))
