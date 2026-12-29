"""The screening tier vocabulary, named once.

bibliography.py and suitability.py each carried their own copy of this
tuple. The labels they put beside it differ, because one writes a registry
table and the other a suitability scan, but the tiers themselves are one
vocabulary: adding a tier to one copy and not the other would leave a
candidate silently unsorted in whichever report was missed.
"""
from __future__ import annotations

#: In the order a reader should meet them, best first.
TIER_ORDER = ("tier1_primary", "tier1_pending_label", "tier2_aggregate",
              "blocked", "undetermined", "unusable")
