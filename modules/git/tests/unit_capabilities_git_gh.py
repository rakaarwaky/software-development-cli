"""Unit tests for CapabilitiesGitGh (checks + gate).

Covers FRD FR-GIT-002 / FR-GIT-003 test cases:
- checks: all passing → green (exit 0)
- checks: a failing conclusion → red (exit 1)
- checks: a queued/in-progress check → pending (exit 1)
- checks: empty output → red
- checks: gh non-zero return → GitError
- checks: unparseable output → GitParseError
- gate: matching author → ok
- gate: mismatched author → refused
- gate: --draft on a non-draft PR → refused
- gate: gh non-zero return → GitError
"""

from __future__ import annotations

import json

import pytest

from shared.src.common.taxonomy_sdc_error import GitError, GitParseError
from shared.src.git.taxonomy_git_request import GitChecksRequest, GitGateRequest

from git.src.capabilities_git_checks import CapabilitiesGitChecks
from git.src.capabilities_git_gate import CapabilitiesGitGate


class _Result:
    """Minimal CompletedProcess stand-in."""

    def __init__(self, returncode=0, stdout="", stderr=""):
        self.returncode = returncode
        self.stdout = stdout
        self.stderr = stderr


class _Runner:
    """Injectable runner returning a canned _Result."""

    def __init__(self, result):
        self.result = result
        self.calls = []

    def __call__(self, args):
        self.calls.append(list(args))
        return self.result


def _cap(result):
    return CapabilitiesGitChecks(runner=_Runner(result))


def _gate_cap(result):
    from git.src.capabilities_git_gate import CapabilitiesGitGate
    return CapabilitiesGitGate(runner=_Runner(result))


def _checks_payload(rollup):
    return _Result(stdout=json.dumps({"statusCheckRollup": rollup}))


# ─── checks: green ───────────────────────────────────────────────────


class TestChecksGreen:
    def test_all_passing_is_green(self):
        rollup = [
            {"status": "COMPLETED", "conclusion": "SUCCESS"},
            {"status": "COMPLETED", "conclusion": "NEUTRAL"},
        ]
        result = _cap(_checks_payload(rollup)).checks(GitChecksRequest(pr=42))
        assert result.state == "green"
        assert result.green is True
        assert result.per_check == []


# ─── checks: red ─────────────────────────────────────────────────────


class TestChecksRed:
    def test_failing_conclusion_is_red(self):
        rollup = [
            {"status": "COMPLETED", "conclusion": "SUCCESS"},
            {"status": "COMPLETED", "conclusion": "FAILURE"},
        ]
        result = _cap(_checks_payload(rollup)).checks(GitChecksRequest(pr=42))
        assert result.state == "red"
        assert result.green is False
        assert len(result.per_check) == 1

    def test_empty_output_is_red(self):
        result = _cap(_Result(stdout="")).checks(GitChecksRequest(pr=42))
        assert result.state == "red"
        assert result.green is False


# ─── checks: pending ─────────────────────────────────────────────────


class TestChecksPending:
    def test_in_progress_is_pending(self):
        rollup = [
            {"status": "COMPLETED", "conclusion": "SUCCESS"},
            {"status": "IN_PROGRESS", "conclusion": ""},
        ]
        result = _cap(_checks_payload(rollup)).checks(GitChecksRequest(pr=42))
        assert result.state == "pending"
        assert result.green is False
        assert len(result.per_check) == 1


# ─── checks: error paths ─────────────────────────────────────────────


class TestChecksErrors:
    def test_gh_nonzero_raises_git_error(self):
        cap = _cap(_Result(returncode=1, stderr="gh: not found"))
        with pytest.raises(GitError, match="gh pr checks failed"):
            cap.checks(GitChecksRequest(pr=42))

    def test_unparseable_output_raises_parse_error(self):
        cap = _cap(_Result(stdout="not json{"))
        with pytest.raises(GitParseError, match="could not parse gh checks"):
            cap.checks(GitChecksRequest(pr=42))

    def test_ansi_is_stripped_before_parse(self):
        raw = json.dumps({"statusCheckRollup": [{"status": "COMPLETED", "conclusion": "SUCCESS"}]})
        colored = "\x1b[32m" + raw + "\x1b[0m"
        result = _cap(_Result(stdout=colored)).checks(GitChecksRequest(pr=42))
        assert result.state == "green"


# ─── gate: ok ────────────────────────────────────────────────────────


class TestGateOk:
    def test_matching_author_is_ok(self):
        payload = _Result(stdout=json.dumps({"author": {"login": "rakaarwaky"}}))
        result = _gate_cap(payload).gate(GitGateRequest(pr=42))
        assert result.ok is True
        assert result.author == "rakaarwaky"

    def test_custom_author_override(self):
        payload = _Result(stdout=json.dumps({"author": {"login": "someone"}}))
        result = _gate_cap(payload).gate(GitGateRequest(pr=42, author="someone"))
        assert result.ok is True


# ─── gate: refused ───────────────────────────────────────────────────


class TestGateRefused:
    def test_mismatched_author_is_refused(self):
        payload = _Result(stdout=json.dumps({"author": {"login": "stranger"}}))
        result = _gate_cap(payload).gate(GitGateRequest(pr=42))
        assert result.ok is False
        assert "author=stranger" in result.reason

    def test_draft_gate_on_nondraft_is_refused(self):
        payload = _Result(
            stdout=json.dumps({"author": {"login": "rakaarwaky"}, "isDraft": False})
        )
        result = _gate_cap(payload).gate(GitGateRequest(pr=42, draft=True))
        assert result.ok is False
        assert "not a draft" in result.reason

    def test_empty_output_is_refused(self):
        result = _gate_cap(_Result(stdout="")).gate(GitGateRequest(pr=42))
        assert result.ok is False
        assert result.reason == "no PR data"


# ─── gate: error paths ───────────────────────────────────────────────


class TestGateErrors:
    def test_gh_nonzero_raises_git_error(self):
        cap = _cap(_Result(returncode=1, stderr="gh: bad ref"))
        with pytest.raises(GitError, match="gh pr view failed"):
            cap.gate(GitGateRequest(pr=42))

    def test_unparseable_output_raises_parse_error(self):
        cap = _cap(_Result(stdout="not json{"))
        with pytest.raises(GitParseError, match="could not parse gh pr view"):
            cap.gate(GitGateRequest(pr=42))