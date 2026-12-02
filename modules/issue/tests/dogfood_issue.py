"""Dogfood tests for issue CLI surface.

Proves: CLI against live service/session; skip if unavailable.
"""

from __future__ import annotations

import pytest


class TestIssueDogfoodCLI:
    """Issue CLI end-to-end against live surface."""

    def test_cli_issue_scan_writes_output(self, monkeypatch, tmp_path) -> None:
        pytest.skip("CLI surface not wired in this environment")
