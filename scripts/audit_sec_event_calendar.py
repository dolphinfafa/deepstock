"""Check timing and possible date exclusions in the pinned December 24 development evidence.

Read identifiers, timestamps and calendar dates only. Do not infer membership,
sample controls, evaluate returns, write to the study or rerun a trial.
"""
from __future__ import annotations

from collections import defaultdict
import csv
from datetime import date, datetime, timedelta
import gzip
import json
from pathlib import Path

import pandas as pd

from deepstock.data.store import DataQualityError, ROOT, digest
from deepstock.research import ledger
from deepstock.strategies.us.sec_events import sessions


RUN = "m3-20261224T120538Z"
EVENTS = "events-lag30.csv.gz"
LEDGER = "trial-ledger.jsonl"
BENCHMARK = "benchmarks-20261207/prices/SPY.csv.gz"
PINS = {
    EVENTS: "7750a45a665bdc320de90040328d936a2f8abca85b987f1b2e9410ef158aaf52",
    LEDGER: "b161e27a50e635bd2fdf3f629f39ae7ceeec20bda9bb128c990d14fc1ab6a316",
    f"{RUN}/H2-v1_horizon-events.csv.gz": "4d087c158d0c590c6e28f8dfa8c32e693999fa03228b58f71a1c2271a3831b44",
    f"{RUN}/H3-v1_horizon-events.csv.gz": "099bef508dd0a12cd350df3dd5cf82001e27550f6cffbb3cd5467198791476d8",
}
START, END = "2015-01-01", "2024-12-31"


def verify(root: Path) -> None:
    for name, expected in PINS.items():
        if digest(root / name) != expected:
            raise DataQualityError(f"Unexpected study evidence in {name}")
    rows = ledger.verify(root / LEDGER)
    benchmark = digest(root / BENCHMARK)
    if (len(rows) != 2 or {r["hypothesis"] for r in rows} != {"H2", "H3"}
            or any(r["data_versions"]["spy"] != benchmark for r in rows)):
        raise DataQualityError("Unrecognized trial or benchmark")


def entry_dates(path: Path) -> list[str]:
    calendar = []
    with gzip.open(path, "rt", encoding="utf-8") as stream:
        if stream.readline().split(",", 1)[0] != "date":
            raise DataQualityError("Expected leading date field")
        for line in stream:
            day = line[:10]
            if day > END:
                break
            if day >= START:
                calendar.append(day)
            if day == END:
                break
    if calendar != [d.isoformat() for d in sessions.sessions_between(date.fromisoformat(START), date.fromisoformat(END))]:
        raise DataQualityError("Development benchmark dates differ from XNYS")
    return calendar[:-4]  # Only entries with a full five-session horizon.


def guard_changes(dates, old, new, centers, *, guard=10, radius=250):
    """Compare date eligibility for fixed historical centers, without any draws."""
    pos = {day: i for i, day in enumerate(dates)}

    def excluded(days):
        return {j for d in days if d in pos
                for j in range(max(0, pos[d] - guard), min(len(dates), pos[d] + guard + 1))}

    before, after = excluded(old), excluded(new)
    delta = before ^ after
    active = {j for j in delta if any(abs(pos[c] - j) <= radius for c in centers)}
    return {"centers": sum(any(abs(pos[c] - j) <= radius for j in active) for c in centers),
            "added": [dates[j] for j in sorted(active & before)],
            "removed": [dates[j] for j in sorted(active & after)]}


def compare(events, selected, dates):
    families = {"H2": "5.02", "H3": "2.02"}
    counts, changes, touched = 0, [], set()
    before, after = defaultdict(set), defaultdict(set)
    for row in events:
        old = row["session"]
        if not START <= old <= END:
            continue
        counts += 1
        new = old
        accepted = datetime.fromisoformat(row["acceptance_at"])
        public = sessions.sec_public_at(accepted, row["form"])
        if public != datetime.fromisoformat(row["sec_public_at"]):
            new = sessions.assign_session(max(public, accepted + timedelta(minutes=30)))[0].isoformat()
            if not START <= new <= END:
                raise DataQualityError("Calendar adjustment crosses the development boundary")
            changes.append({"items": row["items"], "filing_date": row["filing_date"], "old": old, "new": new})
            touched.add(row["accession"])
        for hypothesis, item in families.items():
            if item in row["items"].split(","):
                key = hypothesis, row["symbol"]
                before[key].add(old)
                after[key].add(new)
    impacted = defaultdict(list)
    overlaps = {}
    for hypothesis, frame in selected.items():
        overlaps[hypothesis] = int(frame["accession"].isin(touched).sum())
        for key in before:
            if key[0] == hypothesis and before[key] != after[key]:
                centers = frame.loc[frame["symbol"] == key[1], "session"].tolist()
                impacted[hypothesis].append(guard_changes(dates, before[key], after[key], centers))
    return {"events": counts, "timing_changes": changes, "selected_overlaps": overlaps,
            "control_date_changes": dict(impacted), "draws": 0, "holdout_locked": True}


def audit(root: Path) -> dict:
    verify(root)
    dates = entry_dates(root / BENCHMARK)
    selected = {h: pd.read_csv(root / RUN / f"{h}-v1_horizon-events.csv.gz",
                               usecols=["accession", "symbol", "session"], dtype=str)
                for h in ("H2", "H3")}
    with gzip.open(root / EVENTS, "rt", encoding="utf-8") as stream:
        report = compare(csv.DictReader(stream), selected, dates)
    if report["events"] != 40519:
        raise DataQualityError("Unexpected development event count")
    verify(root)
    return report


if __name__ == "__main__":
    print(json.dumps(audit(ROOT / "artifacts/research/us_sec_event_history"), sort_keys=True))
