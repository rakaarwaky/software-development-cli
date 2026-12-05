"""Unit tests for the issue open capability validation logic."""

from __future__ import annotations

from issue.src.capabilities_issue_open import _validate_issue_json


class TestValidateIssueJson:
    """_validate_issue_json returns empty list for valid input."""

    def test_valid_minimal(self) -> None:
        data = {
            "repo": "owner/repo",
            "issues": [
                {
                    "pr_id": "PR-1",
                    "title": "T",
                    "body": "B",
                    "frs": ["FR-1"],
                }
            ],
        }
        assert _validate_issue_json(data) == []

    def test_multiple_prs(self) -> None:
        data = {
            "repo": "owner/repo",
            "issues": [
                {"pr_id": "PR-1", "title": "T1", "body": "B1", "frs": ["FR-1", "FR-2"]},
                {"pr_id": "PR-2", "title": "T2", "body": "B2", "frs": ["FR-3"]},
            ],
        }
        assert _validate_issue_json(data) == []

    def test_top_level_not_dict(self) -> None:
        assert "top-level" in _validate_issue_json([])[0]

    def test_missing_repo(self) -> None:
        data = {"issues": [{"pr_id": "PR-1", "title": "T", "body": "B", "frs": ["FR-1"]}]}
        violations = _validate_issue_json(data)
        assert any("repo" in v for v in violations)

    def test_empty_repo(self) -> None:
        data = {"repo": "", "issues": [{"pr_id": "PR-1", "title": "T", "body": "B", "frs": ["FR-1"]}]}
        violations = _validate_issue_json(data)
        assert any("repo" in v for v in violations)

    def test_missing_issues(self) -> None:
        violations = _validate_issue_json({"repo": "o/r"})
        assert any("issues" in v for v in violations)

    def test_empty_issues(self) -> None:
        violations = _validate_issue_json({"repo": "o/r", "issues": []})
        assert any("empty" in v for v in violations)

    def test_entry_missing_pr_id(self) -> None:
        data = {"repo": "o/r", "issues": [{"title": "T", "body": "B", "frs": ["FR-1"]}]}
        violations = _validate_issue_json(data)
        assert any("pr_id" in v for v in violations)

    def test_entry_missing_frs(self) -> None:
        data = {"repo": "o/r", "issues": [{"pr_id": "PR-1", "title": "T", "body": "B"}]}
        violations = _validate_issue_json(data)
        assert any("frs" in v for v in violations)

    def test_entry_empty_frs(self) -> None:
        data = {"repo": "o/r", "issues": [{"pr_id": "PR-1", "title": "T", "body": "B", "frs": []}]}
        violations = _validate_issue_json(data)
        assert any("frs" in v for v in violations)

    def test_entry_frs_not_list(self) -> None:
        data = {"repo": "o/r", "issues": [{"pr_id": "PR-1", "title": "T", "body": "B", "frs": "FR-1"}]}
        violations = _validate_issue_json(data)
        assert any("frs" in v for v in violations)

    def test_entry_frs_non_string_item(self) -> None:
        data = {"repo": "o/r", "issues": [{"pr_id": "PR-1", "title": "T", "body": "B", "frs": [123]}]}
        violations = _validate_issue_json(data)
        assert any("frs" in v for v in violations)

    def test_entry_not_dict(self) -> None:
        data = {"repo": "o/r", "issues": ["not-a-dict"]}
        violations = _validate_issue_json(data)
        assert any("object" in v for v in violations)
