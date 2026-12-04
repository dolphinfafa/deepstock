"""Form 8-K item taxonomy and event-set v1 classification.

The Form 8-K item captions and description matching are a source contract and
live in deepstock.data.sec_edgar. This module adds the event-set v1 trigger
items, co-items and type priority used by the shadow pilot.
"""
from __future__ import annotations

from deepstock.data.sec_edgar import ITEM_TITLES, item_number  # noqa: F401  (re-exported)

TRIGGER_ITEMS = ("2.02", "5.02", "4.02", "2.06", "1.01")
CO_ITEMS = ("7.01", "9.01")
TYPE_PRIORITY = ("4.02", "2.06", "5.02", "2.02", "1.01")
EVENT_TYPES = {
    "4.02": "non_reliance",
    "2.06": "material_impairment",
    "5.02": "officer_director_change",
    "2.02": "results_of_operations",
    "1.01": "material_agreement",
}


def classify_items(items: list[str]) -> str | None:
    """Return the event-set v1 type for a list of item numbers, or None."""
    present = set(items)
    for item in TYPE_PRIORITY:
        if item in present:
            return EVENT_TYPES[item]
    return None


def trigger_items(items: list[str]) -> list[str]:
    return [item for item in TYPE_PRIORITY if item in set(items)]
