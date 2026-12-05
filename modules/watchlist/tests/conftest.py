"""Fixtures for watchlist capability tests.

Isolates ``Path.home()`` so the watchlist resolves under a temp dir, and
provides a pre-seeded ``repo.json``.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

_MODULES_ROOT = Path(__file__).resolve().parents[2]
if str(_MODULES_ROOT) not in sys.path:
    sys.path.append(str(_MODULES_ROOT))

from shared.src.utility_sdc_common import bootstrap_ns_roots

bootstrap_ns_roots()

import pytest


@pytest.fixture()
def isolated_home(tmp_path, monkeypatch):
    """Isolate ``Path.home()`` to a temp directory."""
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    return tmp_path


@pytest.fixture()
def develop_root(isolated_home):
    """Return the isolated develop root and create it."""
    root = isolated_home / "develop"
    root.mkdir(parents=True, exist_ok=True)
    return root


@pytest.fixture()
def repo_json(develop_root):
    """Write a ``repo.json`` with two entries and return its path."""
    path = develop_root / "repo.json"
    path.write_text(
        json.dumps(
            {
                "repos": [
                    {
                        "name": "my-repo",
                        "path": "/tmp/my-repo",
                        "url": "https://github.com/rakaarwaky/my-repo.git",
                        "branch": "main",
                        "ci.yaml": "ready",
                        "mergify.yaml": "ready",
                        "release.yaml": "need-setup",
                    },
                    {
                        "name": "other-repo",
                        "path": "/tmp/other-repo",
                        "url": "https://github.com/rakaarwaky/other-repo.git",
                        "branch": "develop",
                        "ci.yaml": "ready",
                        "mergify.yaml": "need-setup",
                        "release.yaml": "need-setup",
                    },
                ]
            }
        )
    )
    return path


@pytest.fixture()
def repo_json_trailing_comma(develop_root):
    """Write a ``repo.json`` with a trailing comma (strict JSON rejects)."""
    path = develop_root / "repo.json"
    path.write_text(
        '{\n  "repos": [\n    {\n      "name": "my-repo",\n'
        '      "path": "/tmp/my-repo",\n      "url": "https://github.com/rakaarwaky/my-repo.git",\n'
        '      "branch": "main",\n'
        '      "ci.yaml": "ready",\n      "mergify.yaml": "ready",\n'
        '      "release.yaml": "need-setup",\n    },\n  ],\n}\n'
    )
    return path
