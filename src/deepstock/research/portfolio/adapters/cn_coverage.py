"""Explain input gaps without selecting securities, calculating scores or using prices."""
from __future__ import annotations

from bisect import bisect_left
from collections import Counter
import math

import numpy as np

from ..fundamentals import local_date


def _name_reason(rows, day):
    if any(not row["start_date"] for row in rows):
        return "undated_start"
    matches = [r for r in rows if r["start_date"] <= day <= (r["end_date"] or "99991231")]
    if not matches:
        return "uncovered"
    if len(matches) > 1:
        return "overlap"
    row = matches[0]
    if not row["ann_date"]:
        return "missing_notice"
    if not (row["name"] or "").strip():
        return "blank_name"
    if row["ann_date"] == day:
        return "same_day_notice"
    return "future_notice" if row["ann_date"] > day else "unresolved"


def name_details(days, listed, bounds, rows, known, cutoffs, monthly, *, invalid=False):
    """Each unknown session gets one primary explanation. Month-end counts may overlap."""
    counts = Counter()
    left, right = bounds
    for i in np.flatnonzero(~known[left:right]) + left:
        day = days[i]
        reason = "invalid_history" if invalid else _name_reason(rows, day)
        counts["unknown_st_reason_" + reason] += 1
        if day == listed:
            counts["unknown_st_listing_day"] += 1
        if i in cutoffs:
            counts["unknown_st_at_cutoff"] += 1
            monthly[day]["unknown_st"] += 1
            if (local_date(day) - local_date(listed)).days >= 365:
                counts["unknown_st_at_cutoff_after_year"] += 1
                monthly[day]["unknown_st_after_year"] += 1
    return counts


def income_details(days, bounds, records, cutoffs, monthly):
    """Partition development issuer-months by the vintage visible before that day."""
    counts = Counter()
    left, right = bounds
    published = [r["announced_at"].date() for r in records]
    for i in cutoffs:
        if not left <= i < right:
            continue
        day = days[i]
        j = bisect_left(published, local_date(day)) - 1
        if j < 0:
            reason = "not_yet_available"
        elif records[j]["conflicting_input"]:
            reason = "conflicting_input"
        elif not math.isfinite(records[j]["value"]):
            reason = "incomplete"
        else:
            reason = "available"
        counts["income_at_cutoff_" + reason] += 1
        if reason != "available":
            monthly[day]["income_" + reason] += 1
    return counts
