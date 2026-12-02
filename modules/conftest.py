"""Root conftest — bootstraps sys.path for all sdc module tests.

Ensures ``modules/`` is on ``sys.path`` so that ``shared``, ``git``,
``host``, ``issue``, ``memory``, ``planner``, ``worktree``, and ``cli``
are importable as top-level packages in every test module.
"""

from __future__ import annotations

import sys
from pathlib import Path

_MODULES_ROOT = Path(__file__).resolve().parent
if str(_MODULES_ROOT) not in sys.path:
    sys.path.append(str(_MODULES_ROOT))

for _m in ("shared", "cli", "planner", "memory", "host", "issue", "worktree", "git"):
    _src = _MODULES_ROOT / _m / "src"
    if _src.is_dir():
        _p = str(_src)
        if _p not in sys.path:
            sys.path.append(_p)
