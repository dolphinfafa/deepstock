"""Receipt dates do not establish historical delivery of the underlying C1 close."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime, timezone
import json
from pathlib import Path
from zoneinfo import ZoneInfo

from deepstock.data.cn_panel import DAILY, FIELDS, Archive, Request
from scripts.report_cn_listing_gaps import SESSION_SHA
from scripts.report_cn_opening_checks import calendar_slots
from scripts.report_cn_panel_admission import DEFAULT, POLICY, POLICY_SHA, reference, text_sha256, verified_manifests
from scripts.report_cn_turnover_suspensions import SAFETY, persist
from scripts.report_cn_turnover_windows import AREA, pin, require


LOCAL = ZoneInfo("Asia/Shanghai")
PROOF = "9ef13eeae7b52ec16911d348d84b30a7148d23146a9f2afb2ed7d06a4f42ccd5"


def compare(day, next_day, time):
    """Use actual next exchange session across holidays. Times must be offset-aware."""
    end = datetime.strptime(day + "1500", "%Y%m%d%H%M").replace(tzinfo=LOCAL)
    opening = datetime.strptime(next_day + "0930", "%Y%m%d%H%M").replace(tzinfo=LOCAL)
    captured = datetime.fromisoformat(time)
    require(end < opening and day < next_day and captured.utcoffset() is not None, "Invalid clock")
    local = captured.astimezone(LOCAL)
    require(local.date() >= end.date(), "Impossible earlier daily retrieval")
    if local <= end:
        return "by_close"
    if local < opening:
        return "between"
    return "at_or_after_open"


def inspect(base):
    require(text_sha256(POLICY) == POLICY_SHA and json.loads(POLICY.read_bytes())["signal"]["cutoff"]
            == "15:00 Asia/Shanghai on the last session of each month", "Changed policy or cutoff")
    root = base / DEFAULT.name
    bank = Archive(root)
    sessions, names, references = reference(bank, "development")
    versions, stamps = verified_manifests(root, "development", ["sessions"], sessions, names, references)
    require(stamps["sessions"]["versions_sha256"] == SESSION_SHA and len(sessions) == 2674
            and DAILY == ("daily", "daily_basic", "adj_factor", "stk_limit", "suspend_d"), "Different calendar")
    fields = {k: FIELDS[k].split(",") for k in DAILY}
    records = []
    for i, role in calendar_slots(sessions).items():
        if role != "month_end":
            continue
        current, following = sessions[i:i+2]
        sources = {}
        for api in DAILY:
            request = Request(api, {"trade_date": current})
            rows, key = bank.read(request)
            require(versions[request.key] == key and all(r["trade_date"] == current for r in rows),
                    "Unexpected archive or date")
            stamp = bank.store.get(key)["contract"]["retrieved_at_utc"]
            state = compare(current, following, stamp)
            require(datetime.fromisoformat(stamp).astimezone(timezone.utc).isoformat() == stamp,
                    "Unexpected recording format")
            sources[api] = dict(source=key, request=request.key, observed=stamp, state=state, rows=len(rows))
        records.append(dict(day=current, next_session=following, sources=sources))
    require(len(records) == len({x["day"] for x in records}) == 108
            and len({r["source"] for d in records for r in d["sources"].values()}) == 540
            and records[0]["day"] == "20111230" and records[-1]["day"] == "20201130",
            "Duplicate or incomplete evidence")
    return dict(policy=POLICY_SHA, sessions=SESSION_SHA, fields=fields, records=records, **SAFETY)


def summary(records):
    fields = {k: Counter(r["sources"][k]["state"] for r in records) for k in DAILY}
    dates = [datetime.fromisoformat(r["observed"]).astimezone(LOCAL).date().isoformat()
             for d in records for r in d["sources"].values()]
    return dict(cutoffs=len(records), receipts=len(dates), first_capture=min(dates), last_capture=max(dates),
                clocks=fields, unknown_historical_delivery=len(dates))


def report(base=DEFAULT.parent, *, save=False):
    data = inspect(base)
    require(pin(data) == PROOF, "Changed archive timing")
    if save:
        persist(base / AREA / "receipt_clocks", data)
    return dict(proof=PROOF, summary=summary(data["records"]), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
