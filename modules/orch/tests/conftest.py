"""Orch test fixtures — shared across the orch feature tests.

Isolates ``Path.home()`` to a temp dir so the orch Run dir (under
``~/develop/<repo>/orch``) resolves under the fixture, never the real
home.
"""

from __future__ import annotations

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
