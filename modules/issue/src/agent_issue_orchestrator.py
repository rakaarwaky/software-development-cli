"""Issue agent orchestrator (AES agent layer).

Routes issue requests to the correct capability by action (scan,
classify, run, validate, verify, cache, ledger). Pure dispatch — no I/O,
no computation of its own.
"""

from __future__ import annotations

from issue.src.contract_issue_aggregate import IIssueAggregate
from issue.src.contract_issue_protocol import (
    IIssueCacheProtocol,
    IIssueClassifyProtocol,
    IIssueLedgerProtocol,
    IIssueRunProtocol,
    IIssueScanProtocol,
    IIssueValidateProtocol,
    IIssueVerifyProtocol,
)
from issue.src.taxonomy_issue_request import IssueRequest, IssueResult
from shared.src.taxonomy_sdc_error import IssueUsageError

_SCAN_ACTION = "scan"
_CLASSIFY_ACTION = "classify"
_RUN_ACTION = "run"
_VALIDATE_ACTION = "validate"
_VERIFY_ACTION = "verify"
_CACHE_ACTION = "cache"
_LEDGER_ACTION = "ledger"


# ─── Block 1: Module Declaration ───────────────────────────────────────


class IssueAgent(IIssueAggregate):
    """Agent orchestrator for the issue feature.

    Routes each issue request to the owning capability seam. The run
    capability is the full pipeline driver; the others are the individual
    steps the surface exposes as subcommands.
    """

    def __init__(
        self,
        scan_cap: IIssueScanProtocol,
        classify_cap: IIssueClassifyProtocol,
        run_cap: IIssueRunProtocol,
        validate_cap: IIssueValidateProtocol,
        verify_cap: IIssueVerifyProtocol,
        cache_cap: IIssueCacheProtocol,
        ledger_cap: IIssueLedgerProtocol,
    ) -> None:
        self._scan = scan_cap
        self._classify = classify_cap
        self._run = run_cap
        self._validate = validate_cap
        self._verify = verify_cap
        self._cache = cache_cap
        self._ledger = ledger_cap

    # ─── Block 2: Module Contract ──────────────────────────────────────

    def execute(self, request: IssueRequest) -> IssueResult:
        if request.action == _SCAN_ACTION:
            return self._scan.scan(request)
        if request.action == _CLASSIFY_ACTION:
            return self._classify.classify(request)
        if request.action == _RUN_ACTION:
            return self._run.run(request)
        if request.action == _VALIDATE_ACTION:
            return self._validate.validate(request)
        if request.action == _VERIFY_ACTION:
            return self._verify.verify(request)
        if request.action == _CACHE_ACTION:
            return self._cache.cache(request)
        if request.action == _LEDGER_ACTION:
            return self._ledger.ledger(request)
        raise IssueUsageError(
            f"issue: unknown action {request.action!r}; expected one of "
            f"scan, classify, run, validate, verify, cache, ledger"
        )

    # Backward-compat alias: the aggregate was historically exposed as
    # ``dispatch``; ``execute`` is the canonical name in the contract.
    dispatch = execute

    # ─── Block 3: Module Helpers ───────────────────────────────────────

    @classmethod
    def create(
        cls,
        scan_cap: IIssueScanProtocol,
        classify_cap: IIssueClassifyProtocol,
        run_cap: IIssueRunProtocol,
        validate_cap: IIssueValidateProtocol,
        verify_cap: IIssueVerifyProtocol,
        cache_cap: IIssueCacheProtocol,
        ledger_cap: IIssueLedgerProtocol,
    ) -> IssueAgent:
        return cls(
            scan_cap=scan_cap,
            classify_cap=classify_cap,
            run_cap=run_cap,
            validate_cap=validate_cap,
            verify_cap=verify_cap,
            cache_cap=cache_cap,
            ledger_cap=ledger_cap,
        )

    def __repr__(self) -> str:
        return "IssueAgent()"
