"""Orch Run-directory lifecycle capability (AES capabilities layer).

Implements ``IOrchRunProtocol``: create a fresh Run dir with its
manifest, or resume the current Run for a repo. This is the entry
point the surface uses for the two Run verbs; it exists as its own
capability (rather than living inside the worker capability) so the
run lifecycle is testable without launching a worker.
"""

from __future__ import annotations

from pathlib import Path

from orch.src.contract_orch_protocol import IOrchRunProtocol
from orch.src.taxonomy_orch_request import OrchRequest, OrchResult
from orch.src.utility_orch_helper import (
    ORCH_RUN_ACTIVE,
    ensure_run_dir,
    materialize_run_dir,
    read_json_file,
    resolve_run_dir,
)

# ─── Block 1: Module Declaration ──────────────────────────────────────


class CapabilitiesOrchRun(IOrchRunProtocol):
    """Run-directory create/resume capability."""

    def __init__(self) -> None:
        pass

    # ─── Block 2: Module Contract ──────────────────────────────────────

    def create(self, request: OrchRequest) -> OrchResult:
        target = request.run_dir or _fresh_run_dir(request.repo, request.objective)
        manifest = Path(target) / "run.json"
        existed = manifest.exists()
        path = ensure_run_dir(target, request.objective)
        data = {}
        if existed:
            data = read_json_file(manifest, "run")
        else:
            data = {
                "id": path.name,
                "objective": request.objective,
                "status": ORCH_RUN_ACTIVE,
            }
        payload = {
            "run_dir": str(path),
            "id": path.name,
            "objective": data.get("objective", ""),
            "status": data.get("status", ORCH_RUN_ACTIVE),
            "created": not existed,
        }
        # DR-S2-012 (smallest mitigation): when a *fresh* Run was just
        # created, also point the repo's ``current`` Run at it so the
        # other verbs (which resolve ``orch/current``) resume this Run
        # instead of a disconnected empty dir. Thread ``--run-dir``
        # explicitly when a skill wants a specific path.
        if not existed and not request.run_dir:
            current = materialize_run_dir("", request.repo, request.objective)
            payload["current_run_dir"] = current
        return OrchResult(payload=payload, exit_code=0)

    def use(self, request: OrchRequest) -> OrchResult:
        target = materialize_run_dir(request.run_dir, request.repo, request.objective)
        path = ensure_run_dir(target, request.objective)
        manifest = path / "run.json"
        data = {}
        if manifest.exists():
            data = read_json_file(manifest, "run")
        return OrchResult(
            payload={
                "run_dir": str(path),
                "id": path.name,
                "objective": data.get("objective", ""),
                "status": data.get("status", ORCH_RUN_ACTIVE),
            },
            exit_code=0,
        )

    # ─── Block 3: Module Helpers ───────────────────────────────────────

    def __repr__(self) -> str:
        return "CapabilitiesOrchRun()"


def _fresh_run_dir(repo: str, objective: str) -> str:
    """Return a fresh per-run Run dir: ``~/develop/<repo>/orch/<ts>-<obj>``.

    DR-S2-012: the repo slug is resolved exactly as ``default_run_dir``
    does (git toplevel when ``repo`` is empty), so a Run and its later
    verbs land under the same tree.
    """
    import time

    from orch.src.utility_orch_helper import _develop_root, default_run_dir

    # Reuse the same slug logic as default_run_dir (drop 'current').
    base = default_run_dir(repo or "")
    # base ends in .../orch/current; replace 'current' with the timestamped run.
    parent = base.rsplit("/", 1)[0]
    stamp = time.strftime("%Y%m%d-%H%M%S")
    slug = (objective or "run").strip().replace(" ", "-")[:24] or "run"
    return str(Path(parent) / f"{stamp}-{slug}")
