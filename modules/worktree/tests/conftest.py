"""Worktree test fixtures — shared across unit, e2e, and acceptance tests."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest


def _git_init(path: Path) -> None:
    subprocess.run(["git", "init"], cwd=path, capture_output=True, check=True)
    subprocess.run(
        ["git", "config", "user.email", "t@t.t"],
        cwd=path,
        capture_output=True,
        check=True,
    )
    subprocess.run(
        ["git", "config", "user.name", "t"], cwd=path, capture_output=True, check=True
    )
    (path / "README.md").write_text("hi", encoding="utf-8")
    subprocess.run(["git", "add", "."], cwd=path, capture_output=True, check=True)
    subprocess.run(
        ["git", "commit", "-m", "init"], cwd=path, capture_output=True, check=True
    )


@pytest.fixture()
def git_repo(tmp_path, monkeypatch):
    repo = tmp_path / "my-repo"
    repo.mkdir()
    _git_init(repo)
    monkeypatch.chdir(repo)
    return repo
