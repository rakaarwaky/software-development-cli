"""Orch decision-gate capability (AES capabilities layer).

Implements ``IOrchGateProtocol``: file-based decision gates. A gate
blocks a task at a round-cap escalation (e.g. a review round cap
reached); the coordinator (or the user) resolves it by writing a
resolution file. Open gates are those without a ``.resolution`` file.
"""

from __future__ import annotations

from orch.src.contract_orch_protocol import IOrchGateProtocol
from orch.src.taxonomy_orch_request import OrchRequest, OrchResult
from orch.src.utility_orch_helper import (
    GATE_APPROVED,
    GATE_DENIED,
    gate_paths,
    list_gates,
    resolve_run_dir,
)

# ─── Block 1: Module Declaration ──────────────────────────────────────


class CapabilitiesOrchGate(IOrchGateProtocol):
    """Decision-gate capability over the Run directory."""

    def __init__(self) -> None:
        pass

    # ─── Block 2: Module Contract ──────────────────────────────────────

    def create(self, request: OrchRequest) -> OrchResult:
        run_dir = resolve_run_dir(request.run_dir, request.repo)
        gate = request.gate
        if not gate:
            raise _usage("orch: gate-create requires --gate <n>")
        if not request.subject:
            raise _usage("orch: gate-create requires --subject <text>")
        paths = gate_paths(run_dir, gate)
        paths["subject"].write_text(request.subject + "\n", encoding="utf-8")
        if request.context:
            paths["context"].write_text(request.context + "\n", encoding="utf-8")
        return OrchResult(
            payload={
                "gate": gate,
                "subject": request.subject,
                "context": request.context,
                "state": "open",
                "path": str(paths["resolution"]),
            },
            exit_code=0,
        )

    def resolve(self, request: OrchRequest) -> OrchResult:
        run_dir = resolve_run_dir(request.run_dir, request.repo)
        gate = request.gate
        if not gate:
            raise _usage("orch: gate-resolve requires --gate <n>")
        if not request.resolution:
            raise _usage("orch: gate-resolve requires --resolution <approved|denied>")
        if request.resolution not in (GATE_APPROVED, GATE_DENIED):
            raise _usage("orch: --resolution must be 'approved' or 'denied'")
        paths = gate_paths(run_dir, gate)
        if not paths["subject"].exists():
            raise _usage(f"orch: gate {gate!r} does not exist in {run_dir}")
        text = request.resolution + (f" {request.note}".rstrip() if request.note else "")
        paths["resolution"].write_text(text + "\n", encoding="utf-8")
        return OrchResult(
            payload={"gate": gate, "resolution": request.resolution, "state": "resolved"},
            exit_code=0,
        )

    def list(self, request: OrchRequest) -> OrchResult:
        run_dir = resolve_run_dir(request.run_dir, request.repo)
        gates = list_gates(run_dir)
        open_gates = [g for g in gates if g["state"] == "open"]
        return OrchResult(
            payload={
                "gates": gates,
                "open": open_gates,
                "open_count": len(open_gates),
            },
            exit_code=0,
        )

    # ─── Block 3: Module Helpers ───────────────────────────────────────

    def __repr__(self) -> str:
        return "CapabilitiesOrchGate()"


def _usage(message: str) -> Exception:
    from shared.src.taxonomy_sdc_error import OrchUsageError

    return OrchUsageError(message)
