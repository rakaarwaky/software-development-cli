"""Unit tests for cache.py.

No network, no gh. Uses a real XDG data home under tmp_path via
``XDG_DATA_HOME`` so tests never write into $HOME or the target repo.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from issue.src import utility_issue_cache as cache

REPO = Path(__file__).resolve().parent / "fixtures" / "sample_repo"


def _discovery(tmp_path: Path) -> Path:
    disc = tmp_path / "test-discovery.json"
    disc.write_text(
        json.dumps(
            {
                "root": ["ROADMAP.md"],
                "features": [
                    {
                        "name": "modules/featurename",
                        "dir": "modules/featurename",
                        "docs": ["modules/featurename/BACKLOG.md"],
                    },
                    {
                        "name": "modules/surfacename",
                        "dir": "modules/surfacename",
                        "docs": ["modules/surfacename/BACKLOG.md"],
                    },
                    {
                        "name": "modules/shared",
                        "dir": "modules/shared",
                        "docs": ["modules/shared/BACKLOG.md"],
                    },
                    {
                        "name": "packages/featurename",
                        "dir": "packages/featurename",
                        "docs": ["packages/featurename/BACKLOG.md"],
                    },
                    {
                        "name": "packages/surfacename",
                        "dir": "packages/surfacename",
                        "docs": ["packages/surfacename/BACKLOG.md"],
                    },
                    {
                        "name": "packages/shared",
                        "dir": "packages/shared",
                        "docs": ["packages/shared/BACKLOG.md"],
                    },
                    {
                        "name": "crates/featurename",
                        "dir": "crates/featurename",
                        "docs": ["crates/featurename/BACKLOG.md"],
                    },
                    {
                        "name": "crates/surfacename",
                        "dir": "crates/surfacename",
                        "docs": ["crates/surfacename/BACKLOG.md"],
                    },
                    {
                        "name": "crates/shared",
                        "dir": "crates/shared",
                        "docs": ["crates/shared/BACKLOG.md"],
                    },
                ],
            }
        ),
        encoding="utf-8",
    )
    return disc


def test_check_emits_extended_feature_schema(monkeypatch: Any, tmp_path: Path) -> None:
    # Point XDG_DATA_HOME at a temp dir so we never write $HOME.
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "xdg"))
    result = cache.check(REPO, _discovery(tmp_path))
    assert set(result.keys()) == {"root", "features"}
    root_entries = result["root"]
    assert all({"path", "cached"} <= set(e) for e in root_entries)
    feature_entries = result["features"]
    assert any(f["name"] == "modules/featurename" for f in feature_entries)
    feat = next(f for f in feature_entries if f["name"] == "modules/featurename")
    assert any(d["path"] == "modules/featurename/BACKLOG.md" for d in feat["docs"])

    # With no cache file written yet, every readable-but-uncached doc
    # reports cached: false.
    assert all(not e["cached"] for e in feat["docs"])


def test_refresh_writes_cache_under_xdag(monkeypatch: Any, tmp_path: Path) -> None:
    xdg = tmp_path / "xdg"
    monkeypatch.setenv("XDG_DATA_HOME", str(xdg))
    cache.check(REPO, _discovery(tmp_path), refresh=True)
    cpath = cache.cache_path(REPO)
    assert cpath.is_file()
    payload = json.loads(cpath.read_text(encoding="utf-8"))
    assert payload["repo"] == str(REPO.resolve())
    assert isinstance(payload["docs"], dict)

    # Re-read: the cached hash must match the current content hash.
    import hashlib

    roadmap_hash = hashlib.sha256((REPO / "ROADMAP.md").read_bytes()).hexdigest()
    assert payload["docs"]["ROADMAP.md"] == roadmap_hash


def test_corrupt_cache_is_silently_rebuilt(monkeypatch: Any, tmp_path: Path) -> None:
    xdg = tmp_path / "xdg"
    monkeypatch.setenv("XDG_DATA_HOME", str(xdg))
    cpath = cache.cache_path(REPO)
    cpath.parent.mkdir(parents=True, exist_ok=True)
    cpath.write_text("{not json", encoding="utf-8")
    # --check against a corrupt cache: the cache is silently rebuilt in
    # memory (no hard failure), and --refresh persists the fresh hashes.
    cache.check(REPO, _discovery(tmp_path), refresh=True)
    payload = json.loads(cpath.read_text(encoding="utf-8"))
    assert payload["repo"] == str(REPO.resolve())
    assert isinstance(payload["docs"], dict)


def test_repo_hash_is_first_12_hex() -> None:
    h = cache.repo_hash(REPO)
    assert len(h) == 12
    assert all(c in "0123456789abcdef" for c in h)
