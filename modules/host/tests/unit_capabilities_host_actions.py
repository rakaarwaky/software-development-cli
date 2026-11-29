"""Tests for CapabilitiesHostActions scratch capability."""

from __future__ import annotations

import pytest

from shared.src.common.taxonomy_sdc_error import HostError
from host.src.capabilities_host_actions import CapabilitiesHostActions


@pytest.fixture()
def actions_cap():
    return CapabilitiesHostActions()


class TestScratch:
    def test_scratch_creates_path(self, actions_cap, develop_root):
        result = actions_cap.scratch("implement")
        assert result.path
        assert result.run_id
        assert len(result.run_id) == 8

    def test_scratch_with_run_id(self, actions_cap, develop_root):
        result = actions_cap.scratch("plan", run_id="abcd1234")
        assert result.run_id == "abcd1234"
        assert "abcd1234" in result.path

    def test_scratch_creates_directory(self, actions_cap, develop_root):
        result = actions_cap.scratch("execute")
        path = develop_root / "execute" / result.run_id
        assert path.is_dir()