"""Shared-kernel constants for the issue domain (AES taxonomy layer).

Policy constants and compiled patterns for the issue-worker pipeline:
state ranking, staleness window, and the regexes that parse Next Action
cells and Done-row evidence. Compile-time literals only (AES401/AES403).
"""

from __future__ import annotations

import re
from typing import Final

# ─── Classification ────────────────────────────────────────────────────

#: Worst-state ranking for per-feature effective state (lower = worse).
STATE_RANK: Final = {
    "in progress": 0,
    "in review": 1,
    "ready": 2,
    "done": 3,
}

#: Rank order for the effective-state label.
RANK_ORDER: Final = ["In Progress", "In Review", "Ready", "Done"]

#: Rows updated more than this many days ago get a staleness flag.
STALENESS_DAYS: Final = 14

#: Matches a ``YYYY-MM-DD`` date inside an Updated cell.
DATE_RE: Final = re.compile(r"(\d{4})-(\d{2})-(\d{2})")

#: Test commands: a single re-runnable gate. The capture stops at shell
#: pipes, backticks, and semicolons so a piped command is not swallowed.
TEST_CMD_RE: Final = re.compile(
    r"(?:Gate:\s*)?("
    r"(?:"
    r"python[3]?|pytest|tox"
    r"|cargo|rustc"
    r"|node|npx|vitest|jest|tsx|deno|bun|yarn|pnpm|npm"
    r"|lint-arwaky-cli"
    r")\b[^\n;`|]+"
    r")"
)

#: A backtick-QUOTED test file path.
TEST_PATH_RE: Final = re.compile(r"`((?:[\w./-]*/tests/[\w./-]+))`")

#: The doc-advance clause embedded in some Next Action cells.
ADVANCE_CLAUSE_RE: Final = re.compile(
    r";\s*then set row [\w.-]+ Next Action to \"done\" in .*$"
)

#: A trailing test-command clause in the action text.
TEST_CLAUSE_RE: Final = re.compile(
    r";\s*(?:`)?(?:"
    r"python[3]?|pytest|tox"
    r"|cargo|rustc"
    r"|node|npx|vitest|jest|tsx|deno|bun|yarn|pnpm|npm"
    r"|lint-arwaky-cli"
    r")\b[^,;`]*(?:`)?\s*passes$"
)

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

# ─── Verify ────────────────────────────────────────────────────────────

#: Verification commands across the three supported languages.
CMD_RE: Final = re.compile(
    r"\b(?:"
    r"python[3]?\b|\bpytest\b|\btox\b"
    r"|\bcargo\b|\brustc\b"
    r"|\bnode\b|\bnpx\b|\bvitest\b|\bjest\b|\btsx\b"
    r"|\bdeno\b|\bbun\b|\byarn\b|\bpnpm\b|\bnpm\b"
    r"|\blint-arwaky-cli\b"
    r")[^\n`]*"
)

#: A commit SHA: 7-40 hex chars, optionally backtick-quoted.
SHA_RE: Final = re.compile(r"`?([0-9a-f]{7,40})`?")

#: A pass/fail result token across Python/pytest, Rust/cargo, JS/vitest.
RESULT_RE: Final = re.compile(
    r"\b(?:"
    r"\d+\s+passed"
    r"|\d+\s+failed"
    r"|\d+\s+skipped"
    r"|\d+\s+ok"
    r"|PASS"
    r"|FAIL"
    r"|\bok\b"
    r"|\bexit code \d+\b"
    r"|\bexit \d+\b"
    r"|no failures"
    r"|\b0 failures\b"
    r"|all tests passed"
    r"|tests passed"
    r"|job passed"
    r"|job failed"
    r")\b",
    re.IGNORECASE,
)

# ─── Cache ─────────────────────────────────────────────────────────────

#: Cache directory name under the XDG data home.
CACHE_DIR_NAME: Final = "task-tracker"
#: Category labels — one per issue, matching the dominant classification.
CATEGORY_LABELS: Final = frozenset(
    {
        "incomplete",
        "proof_demand",
        "open",
        "doc_sync",
        "unverified",
        "next_action_pending",
        "pr_orphan",
        "fr_orphan",
        "ds_orphan",
        "dt_orphan",
        "rollup_mismatch",
    }
)
