"""One fixed development sample. No quotes, registrations or eligibility decisions."""
from __future__ import annotations

from collections import Counter, defaultdict
from datetime import datetime
import hashlib
import json
from math import isfinite
from numbers import Real
from zoneinfo import ZoneInfo

from .store import DataQualityError, write_json


SCHEMA = "qmt-cn-status-diagnostic-v1"
CASES_SHA256 = "08361dc718e8ee450f15238abcae632dc089fbc364e459acf245ba03c98a26ec"


def check_cases(cases):
    body = json.dumps(cases, sort_keys=True, separators=(",", ":")).encode()
    if hashlib.sha256(body).hexdigest() != CASES_SHA256:
        raise DataQualityError("Require the exact four-day development sample")
    return sorted({symbol for groups in cases.values() for group in groups.values() for symbol in group})


def _interval_label(day, history):
    # The vendor provides ranges, not announcement timestamps. Never infer
    # a negative observation from an empty response or endpoint convention.
    if not isinstance(history, dict) or history.keys() - {"ST", "*ST", "PT"}:
        raise DataQualityError("Unexpected QMT history shape")
    matched = []
    boundary = False
    for label, ranges in history.items():
        if not isinstance(ranges, list):
            raise DataQualityError("Unexpected QMT history ranges")
        for pair in ranges:
            if (not isinstance(pair, list) or len(pair) != 2 or
                    not all(isinstance(s, str) and len(s) == 8 and s.isascii() and s.isdigit() for s in pair)):
                raise DataQualityError("Unexpected QMT history interval")
            start, stop = pair
            try:
                datetime.strptime(start, "%Y%m%d")
                datetime.strptime(stop, "%Y%m%d")
            except ValueError:
                raise DataQualityError("Invalid QMT history date") from None
            if stop < start:
                raise DataQualityError("Reversed QMT history interval")
            boundary |= day in pair
            if start < day < stop:
                matched.append(label)
    if boundary or len(matched) > 1:
        return "ambiguous_interval"
    if not matched:
        return "outside_returned_ranges" if any(history.values()) else "no_ranges"
    return "pt_interior" if matched[0] == "PT" else "st_interior"


def _daily_flag(day, frame):
    if frame is None or frame.empty:
        return "no_row"
    if len(frame) != 1 or not frame.columns.is_unique or "time" not in frame:
        raise DataQualityError("Ambiguous QMT status sample")
    stamp = frame["time"].iloc[0]
    if not isinstance(stamp, Real) or not isfinite(stamp) or not 10**12 <= stamp < 2 * 10**12:
        raise DataQualityError("Missing QMT daily timestamp")
    actual = datetime.fromtimestamp(stamp / 1000, ZoneInfo("Asia/Shanghai")).strftime("%Y%m%d")
    if actual != day:
        raise DataQualityError("QMT status returned for a different session")
    if "suspendFlag" not in frame:
        return "no_flag"
    flag = frame["suspendFlag"].iloc[0]
    if not isinstance(flag, Real) or not isfinite(flag):
        return "no_flag"
    return {0: "normal", 1: "suspended", -1: "resumed"}.get(flag, "unknown_flag")


def summarize(cases, evidence):
    expected = {s for groups in cases.values() for group in groups.values() for s in group}
    if (set(evidence["ranges"]) != expected or set(evidence["daily"]) != set(cases)
            or set(evidence["progress"]) != set(cases)):
        raise DataQualityError("Incomplete QMT status evidence")
    counts = defaultdict(Counter)
    for day, groups in cases.items():
        requested = [s for group in groups.values() for s in group]
        flags = evidence["daily"][day]
        if (len(requested) != len(set(requested)) or set(requested) != set(flags)
                or evidence["progress"][day] != len(requested)):
            raise DataQualityError("Incomplete QMT status batch")
        for group, symbols in groups.items():
            for code in symbols:
                flag = flags[code]
                if flag not in {"normal", "suspended", "resumed", "no_row", "no_flag", "unknown_flag"}:
                    raise DataQualityError("Unrecognized QMT status observation")
                counts[group]["cases"] += 1
                counts[group][flag] += 1
                counts[group][_interval_label(day, evidence["ranges"][code])] += 1
    return {"groups": dict(counts), "symbols": len(expected), "sessions": len(cases),
            "symbols_with_ranges": sum(bool(any(v.values())) for v in evidence["ranges"].values()),
            "announcement_timestamps": False, "strategy_input_approved": False, "returns_evaluated": False}


def collect_status(xd, cases, run):
    """Child-only diagnostic. The data home and status evidence stay on Windows."""
    symbols = check_cases(cases)
    xd.download_his_st_data()
    evidence = {"ranges": {s: xd.get_his_st_data(s) for s in symbols}, "daily": {}, "progress": {}}
    for day, groups in sorted(cases.items()):
        codes = sorted(s for group in groups.values() for s in group)
        progress = []
        xd.download_history_data2(codes, "1d", start_time=day, end_time=day,
                                  callback=lambda row: progress.append(row.get("finished")),
                                  incrementally=False)
        if not progress or progress[-1] != len(codes):
            raise DataQualityError("Incomplete QMT status download")
        evidence["progress"][day] = int(progress[-1])
        frames = xd.get_market_data_ex(["time", "suspendFlag"], codes, "1d", day, day, -1, "none", False)
        if not isinstance(frames, dict) or frames.keys() - set(codes):
            raise DataQualityError("Unexpected QMT daily response")
        evidence["daily"][day] = {s: _daily_flag(day, frames.get(s)) for s in codes}
    report = summarize(cases, evidence)
    write_json(run / "status-evidence.json", evidence)
    return report
