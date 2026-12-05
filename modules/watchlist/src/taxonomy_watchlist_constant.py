"""Shared-kernel constants for the watchlist domain (AES taxonomy layer).

Policy constants for the repo watchlist feature: valid watchlist actions.
Compile-time literals only (AES401).
"""

from __future__ import annotations

from typing import Final

#: Valid ``sdc watchlist`` actions.
VALID_WATCHLIST_ACTIONS: Final = ("list", "add", "remove")
