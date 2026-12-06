"""Shared-kernel constants for the issue domain (AES taxonomy layer).

Policy constants and compiled patterns for the issue-worker scan
pipeline. Compile-time literals only (AES401/AES403).
"""

from __future__ import annotations

import re
from typing import Final

# ─── Scan ──────────────────────────────────────────────────────────────

#: FR id tokens, any case scope.
FR_ID_RE: Final = re.compile(r"\bFR-[A-Za-z0-9_]+-\d+\b")
DS_ID_RE: Final = re.compile(r"\bDS-[A-Za-z0-9_]+-\d+\b")
DT_ID_RE: Final = re.compile(r"\bDT-[A-Za-z0-9_]+-\d+\b")
PR_ID_RE: Final = re.compile(r"\bPR-[A-Za-z0-9_]+-\d+\b")

#: Doc-level "State: <value>" line near the top of a feature backlog.
DOC_STATE_RE: Final = re.compile(
    r"^State:\s*(?P<value>in.progress|in.review|ready|done)\s*$",
    re.MULTILINE | re.IGNORECASE,
)

#: A markdown table separator cell.
SEPARATOR_CELL_RE: Final = re.compile(r"^:?-+:?$")

#: aes-docs entry heading `### FR-<SCOPE>-NNN: <title>` (H2-H4).
ENTRY_HEADING_RE: Final = re.compile(
    r"^(#{2,4})\s+(?P<id>(?:FR|DS|DT|PR)-[A-Za-z0-9_]+-\d+)(?::\s*(?P<title>.*))?$"
)

#: A level-2 heading.
H2_RE: Final = re.compile(r"^##\s+(?P<title>\S.*?)\s*$")

#: Any heading level 2-6.
ANY_HEADING_RE: Final = re.compile(r"^#{2,6}\s+")

#: Markdown link target inside a table cell.
MD_LINK_RE: Final = re.compile(r"\]\((?P<path>[^)#\s]+)\)")

#: Sections whose entry tables are staged for extraction.
ENTRY_SECTIONS: Final = {"backlog status", "roadmap status"}

#: Feature-directory markers for resolving a Backlog cell link.
FEATURE_DIR_MARKERS: Final = ("modules", "packages", "crates")

#: Table headers that mark a row table.
ID_HEADERS: Final = {"id", "branch"}
STATE_HEADERS: Final = {"state", "doc_state"}
