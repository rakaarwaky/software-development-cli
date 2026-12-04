"""Tests for the release pipeline scripts (bump.sh, changelog.sh, cliff.toml, VERSION).

Validates the release automation added by PR #28:
  - cliff.toml is valid TOML
  - VERSION file matches strict semver
  - bump.sh dry-run works in a temp git repo
  - changelog.sh trims correctly in a temp git repo

These tests are intentionally self-contained: they run the shell scripts in a
throwaway git repository and assert on stdout / exit codes, so they catch
regressions in the release path without needing a full CI environment.
"""

from __future__ import annotations

import os
import re
import subprocess
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]


# ── TOML parsing helper ───────────────────────────────────────────────────

def _load_toml(path: Path) -> dict:
    import tomllib
    return tomllib.loads(path.read_text())


def _git_env() -> dict[str, str]:
    return {
        **os.environ,
        "GIT_AUTHOR_NAME": "test",
        "GIT_AUTHOR_EMAIL": "t@t.io",
        "GIT_COMMITTER_NAME": "test",
        "GIT_COMMITTER_EMAIL": "t@t.io",
    }


def _make_temp_git_repo(tmp: Path, files: dict[str, str]) -> None:
    """Initialize a throwaway git repo and commit each file individually.

    One commit per file keeps the repo history inspectable and the
    preamble shared between tests.
    """
    env = _git_env()
    subprocess.run(["git", "init"], cwd=tmp, check=True, capture_output=True, env=env)
    subprocess.run(["git", "config", "user.name", "test"], cwd=tmp, check=True, capture_output=True, env=env)
    subprocess.run(["git", "config", "user.email", "t@t.io"], cwd=tmp, check=True, capture_output=True, env=env)
    for name, content in files.items():
        (tmp / name).write_text(content)
        subprocess.run(["git", "add", name], cwd=tmp, check=True, capture_output=True, env=env)
        subprocess.run(["git", "commit", "-m", f"init: {name}"], cwd=tmp, check=True, capture_output=True, env=env)


# ── Test: cliff.toml is valid TOML ────────────────────────────────────────

def test_cliff_toml_is_valid():
    cliff = REPO_ROOT / "cliff.toml"
    assert cliff.exists(), f"cliff.toml not found at {cliff}"
    data = _load_toml(cliff)
    assert isinstance(data, dict), "cliff.toml must parse to a TOML table"
    # Basic shape checks
    assert "git" in data, "cliff.toml missing [git] section"
    assert "changelog" in data, "cliff.toml missing [changelog] section"


# ── Test: VERSION matches strict semver ───────────────────────────────────

def test_version_is_strict_semver():
    version_file = REPO_ROOT / "VERSION"
    assert version_file.exists(), f"VERSION file not found at {version_file}"
    text = version_file.read_text().strip()
    assert re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", text), (
        f"VERSION file content {text!r} does not match strict semver X.Y.Z"
    )


# ── Test: bump.sh dry-run in a temp git repo ─────────────────────────────

def test_bump_sh_dry_run_in_temp_repo():
    scripts_dir = REPO_ROOT / "scripts"
    assert (scripts_dir / "bump.sh").exists(), "scripts/bump.sh not found"

    with tempfile.TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir)
        env = _git_env()
        env["SDC_BUMP_PROJECT_ROOT"] = str(tmp)

        _make_temp_git_repo(tmp, {
            "VERSION": "0.0.0\n",
            "cliff.toml": "[git]\nconventional_commits = true\n",
        })
        # A second commit so the changelog range has something to work from.
        (tmp / "VERSION").write_text("0.0.1\n")
        subprocess.run(["git", "add", "VERSION"], cwd=tmp, check=True, capture_output=True, env=env)
        subprocess.run(["git", "commit", "-m", "chore(release): v0.0.1"], cwd=tmp, check=True, capture_output=True, env=env)

        # Explicit-version dry-run (echoes the requested version).
        bump_sh = scripts_dir / "bump.sh"
        result = subprocess.run(
            ["bash", str(bump_sh), "0.0.1", "--dry-run", "--yes"],
            cwd=tmp, capture_output=True, text=True, env=env,
        )
        assert result.returncode == 0, (
            f"bump.sh --dry-run failed (rc={result.returncode}):\n"
            f"stdout: {result.stdout}\nstderr: {result.stderr}"
        )
        assert "New: 0.0.1" in result.stdout, (
            f"Expected 'New: 0.0.1' in bump.sh dry-run stdout:\n{result.stdout}"
        )


def test_bump_sh_patch_bump_in_temp_repo():
    """Exercise the real bump_version() arithmetic, not the explicit-echo branch."""
    scripts_dir = REPO_ROOT / "scripts"
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir)
        env = _git_env()
        env["SDC_BUMP_PROJECT_ROOT"] = str(tmp)

        _make_temp_git_repo(tmp, {
            "VERSION": "0.0.0\n",
            "cliff.toml": "[git]\nconventional_commits = true\n",
        })

        bump_sh = scripts_dir / "bump.sh"
        result = subprocess.run(
            ["bash", str(bump_sh), "patch", "--dry-run", "--yes"],
            cwd=tmp, capture_output=True, text=True, env=env,
        )
        assert result.returncode == 0, (
            f"bump.sh patch --dry-run failed (rc={result.returncode}):\n"
            f"stdout: {result.stdout}\nstderr: {result.stderr}"
        )
        assert "New: 0.0.1" in result.stdout, (
            f"Expected 'New: 0.0.1' from a patch bump of 0.0.0:\n{result.stdout}"
        )


def test_bump_sh_rejects_version_with_more_than_three_components():
    """Regression: the >3-component guard in bump_version() must reject 1.2.3.4."""
    scripts_dir = REPO_ROOT / "scripts"
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir)
        env = _git_env()
        env["SDC_BUMP_PROJECT_ROOT"] = str(tmp)

        _make_temp_git_repo(tmp, {
            "VERSION": "1.2.3.4\n",
        })

        bump_sh = scripts_dir / "bump.sh"
        result = subprocess.run(
            ["bash", str(bump_sh), "patch", "--dry-run", "--yes"],
            cwd=tmp, capture_output=True, text=True, env=env,
        )
        assert result.returncode == 1, (
            f"Expected exit code 1 for 4-component version, got rc={result.returncode}:\n"
            f"stdout: {result.stdout}\nstderr: {result.stderr}"
        )
        assert "more than 3 components" in result.stderr, (
            f"Expected 'more than 3 components' in stderr:\n{result.stderr}"
        )


def test_bump_sh_coerces_leading_zero_components():
    """Regression: 10# arithmetic coercion must decimal-coerce '08' → 8.

    '0.08.0' is the sensitive case: '08' is invalid octal (octal digits
    are 0–7), so without the 10# fix the arithmetic fails or misbehaves.
    With the coercion, minor '08' → 8 and patch '0' → 1, yielding
    '0.8.1'. A leading-zero digit under 8 like '01' is a valid octal,
    so it would not fail — it would just silently produce the wrong
    result.
    """
    scripts_dir = REPO_ROOT / "scripts"
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir)
        env = _git_env()
        env["SDC_BUMP_PROJECT_ROOT"] = str(tmp)

        _make_temp_git_repo(tmp, {
            "VERSION": "0.08.0\n",
        })

        bump_sh = scripts_dir / "bump.sh"
        result = subprocess.run(
            ["bash", str(bump_sh), "patch", "--dry-run", "--yes"],
            cwd=tmp, capture_output=True, text=True, env=env,
        )
        assert result.returncode == 0, (
            f"bump.sh patch on '0.08.0' failed (rc={result.returncode}):\n"
            f"stdout: {result.stdout}\nstderr: {result.stderr}"
        )
        assert "New: 0.8.1" in result.stdout, (
            f"Expected leading zero to be decimal-coerced to 0.8.1:\n{result.stdout}"
        )


def test_bump_sh_lock_command_failure_aborts():
    """Regression: a failing LOCK_CMD must abort the bump, not swallow the failure.

    LOCK_FILE / LOCK_CMD are overridable via SDC_BUMP_LOCK_FILE /
    SDC_BUMP_LOCK_CMD so the abort path can be exercised without editing
    the script. The non-dry-run bump is run in a throwaway git repo so
    no real repo state is mutated.
    """
    scripts_dir = REPO_ROOT / "scripts"
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir)
        env = _git_env()
        env["SDC_BUMP_PROJECT_ROOT"] = str(tmp)
        env["SDC_BUMP_LOCK_FILE"] = "fake.lock"
        env["SDC_BUMP_LOCK_CMD"] = "sh -c 'exit 1'"  # a command that always fails

        _make_temp_git_repo(tmp, {
            "VERSION": "1.2.3\n",
        })
        (tmp / "fake.lock").write_text("stale\n")
        subprocess.run(["git", "add", "fake.lock"], cwd=tmp, check=True, capture_output=True, env=env)
        subprocess.run(["git", "commit", "-m", "add lock"], cwd=tmp, check=True, capture_output=True, env=env)

        bump_sh = scripts_dir / "bump.sh"
        result = subprocess.run(
            ["bash", str(bump_sh), "patch", "--yes", "--no-commit", "--no-changelog"],
            cwd=tmp, capture_output=True, text=True, env=env,
        )
        assert result.returncode == 1, (
            f"Expected exit code 1 when lock command fails, got rc={result.returncode}:\n"
            f"stdout: {result.stdout}\nstderr: {result.stderr}"
        )
        assert "sync_lockfile failed" in result.stderr, (
            f"Expected 'sync_lockfile failed' in stderr:\n{result.stderr}"
        )


def test_bump_sh_dry_run_shows_lock_sync_note():
    """A dry-run with a configured LOCK_CMD must surface the lock-sync caveat."""
    scripts_dir = REPO_ROOT / "scripts"
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir)
        env = _git_env()
        env["SDC_BUMP_PROJECT_ROOT"] = str(tmp)
        env["SDC_BUMP_LOCK_FILE"] = "fake.lock"
        env["SDC_BUMP_LOCK_CMD"] = "uv lock"

        _make_temp_git_repo(tmp, {
            "VERSION": "1.2.3\n",
        })
        (tmp / "fake.lock").write_text("stale\n")

        bump_sh = scripts_dir / "bump.sh"
        result = subprocess.run(
            ["bash", str(bump_sh), "patch", "--dry-run", "--yes"],
            cwd=tmp, capture_output=True, text=True, env=env,
        )
        assert result.returncode == 0, (
            f"bump.sh dry-run with lock config failed (rc={result.returncode}):\n"
            f"stdout: {result.stdout}\nstderr: {result.stderr}"
        )
        assert "Lock sync" in result.stdout, (
            f"Expected dry-run lock sync note in stdout:\n{result.stdout}"
        )


# ── Test: changelog.sh --dry-run trims to 1 release ───────────────────────

def test_changelog_sh_dry_run_keeps_one_drops_one():
    scripts_dir = REPO_ROOT / "scripts"
    assert (scripts_dir / "changelog.sh").exists(), "scripts/changelog.sh not found"

    with tempfile.TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir)
        env = _git_env()

        changelog = """# Changelog

## [v0.0.2] - 2026-01-15
### Added
- Second feature

## [v0.0.1] - 2026-01-10
### Added
- First feature
"""
        _make_temp_git_repo(tmp, {"CHANGELOG.md": changelog})

        changelog_sh = scripts_dir / "changelog.sh"
        result = subprocess.run(
            ["bash", str(changelog_sh), "--dry-run"],
            cwd=tmp, capture_output=True, text=True, env=env,
        )
        assert result.returncode == 0, (
            f"changelog.sh --dry-run failed (rc={result.returncode}):\n"
            f"stdout: {result.stdout}\nstderr: {result.stderr}"
        )
        # The exact dry-run string is the signal; the loose substring it
        # contains adds no information.
        assert "would keep newest 1 of 2 releases" in result.stdout, (
            f"Expected 'would keep newest 1 of 2 releases' in changelog.sh stdout:\n{result.stdout}"
        )
