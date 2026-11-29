"""Issue-domain aggregate contract (AES contract layer, ABC trait).

Single entry point for the issue agent orchestrator: dispatch an
``IssueRequest`` to the right issue capability by action. The surface
calls ``execute`` with an ``IssueRequest`` and gets an ``IssueResult``
back.
"""

from __future__ import annotations

from abc import ABC, abstractmethod

from shared.src.issue.taxonomy_issue_request import IssueRequest, IssueResult


class IIssueAggregate(ABC):
    """Single entry point over the issue agent orchestrator."""

    @abstractmethod
    def execute(self, request: IssueRequest) -> IssueResult:
        """Route the issue request to the correct capability by action."""
        ...