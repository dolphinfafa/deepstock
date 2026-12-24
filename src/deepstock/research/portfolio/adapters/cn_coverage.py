"""Explain input gaps without selecting securities, calculating scores or using prices."""
from __future__ import annotations

from bisect import bisect_left
from collections import Counter
import math

import numpy as np

from deepstock.data.store import DataQualityError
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


def annual_index(rows, through):
    """Retrospective coverage metadata only. Never pass this index to a signal."""
    result = {}
    for row in rows:
        actual = row.get("f_ann_date")
        if (str(row["report_type"]) != "1" or not actual or actual > through
                or not row["end_date"].endswith("1231")):
            continue
        year = int(row["end_date"][:4])
        # This field can help diagnose delayed revisions. It cannot establish
        # the original value or make a record tradable on an earlier date.
        nominal = row.get("ann_date")
        try:
            local_date(nominal)
        except DataQualityError:
            nominal = "99991231"
        result[year] = min(result.get(year, ("99991231", "99991231")), (actual, nominal))
    return result


def income_details(days, bounds, records, cutoffs, monthly, *, listed=None, annual=None, invalid=False):
    """Partition development issuer-months by the vintage visible before that day."""
    counts = Counter()
    left, right = bounds
    published = [r["announced_at"].date() for r in records]
    for i in cutoffs:
        if not left <= i < right:
            continue
        day = days[i]
        j = bisect_left(published, local_date(day)) - 1
        if invalid:
            reason = "invalid_history"
        elif j < 0:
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
        if listed is None or (local_date(day) - local_date(listed)).days < 365:
            continue
        counts["income_after_year_" + reason] += 1
        if reason != "incomplete":
            continue
        missing = records[j]["missing_inputs"]
        counts["incomplete_after_year_" + ("_and_".join(missing) or "missing_value")] += 1
        if "prior_annual" in missing and annual is not None:
            year = records[j]["period_end"].year - 1
            if year not in annual:
                counts["prior_annual_absent_in_window"] += 1
                continue
            actual, nominal = annual[year]
            if actual < day:
                raise DataQualityError("Annual coverage disagrees with the visible financial vintage")
            counts["prior_annual_later_in_window"] += 1
            if nominal < day:
                counts["prior_annual_earlier_nominal_date"] += 1
    return counts
