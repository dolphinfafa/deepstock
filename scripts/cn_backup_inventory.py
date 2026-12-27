"""Freeze existing paired C1 fields within the documented backup date span. Offline only."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

from deepstock.data.cn_panel import MAINLAND, Request
from scripts.capture_cn_turnover_controls import pairing
from scripts.report_cn_turnover_controls import AREA, DEFAULT, REGISTER as PAIRED, SCOPE, pin, require
from scripts.report_cn_dated_repairs import load, persist
from scripts.report_cn_turnover_suspensions import SAFETY


FOLDER = "cn-backup-fields-20261228"
API = "bak_daily"
COLUMNS = ("ts_code", "trade_date", "close", "turn_over", "total_share", "float_share", "vol")
SAMPLE = "0ce67f2691869c20fae3680473a9701e520086587643a06876f0f3032f75b6a1"
QUEUE = "4d302344db149a4606f24c52ed8ced99e0fe6468914df18c493df2f4e5b27901"


class Dated(Request):
    @property
    def body(self):
        require(self.api == API and set(self.params) == {"ts_code", "trade_date"}
                and MAINLAND.fullmatch(self.params["ts_code"])
                and "20170701" <= self.params["trade_date"] <= "20201231", "Different backup scope")
        return dict(api_name=self.api, params=self.params, fields=",".join(COLUMNS))


def stages(pairs, sessions, rows):
    kept, earlier = [], []
    valid = set(sessions)
    keys = set()
    for i, (day, kind, case, peer) in enumerate(pairs):
        require(day in valid and "20100101" <= day <= "20201231" and case != peer and case[-2:] == peer[-2:],
                "Wrong day or peer")
        for j, (label, code) in enumerate((("case", case), ("peer", peer))):
            item = rows[2*i + j]
            require((item["day"], item["label"], item["code"], item["group"]) == (day, kind, code, label)
                    and (day, code) not in keys, "Repeated or changed date pair")
            keys.add((day, code))
        (earlier if day < "20170701" else kept).append(i)
    require(len(keys) == len(rows) == 2*len(pairs), "Unverified historical pair")
    return earlier, kept


def requested(pairs, indices):
    jobs = []
    for i in indices:
        d, _, case, peer = pairs[i]
        jobs.extend(Dated(API, dict(ts_code=c, trade_date=d)) for c in (case, peer))
    require(len({q.key for q in jobs}) == len(jobs), "Repeated backup request")
    return jobs


def inspect(base):
    pairs, sessions = pairing(base)
    previous = load(base / AREA / "pairs", PAIRED)
    require(previous["pairs"] == SCOPE and len(pairs) == 367, "Different historical file")
    left, chosen = stages(pairs, sessions, previous["records"])
    jobs = requested(pairs, chosen)
    inventory = dict(earlier=left, chosen=chosen, source=SCOPE, pairs=PAIRED, jobs=[q.key for q in jobs], **SAFETY)
    return inventory, pairs, jobs


def summary(result, pairs):
    return {k: dict(n=len(result[k]), kinds=Counter(pairs[i][1] for i in result[k]),
                    days=len({pairs[i][0] for i in result[k]}), years=Counter(pairs[i][0][:4] for i in result[k]))
            for k in ("earlier", "chosen")}


def report(base=DEFAULT.parent, *, save=False):
    packet, pairs, jobs = inspect(base)
    require(pin(packet) == SAMPLE and pin(packet["jobs"]) == QUEUE, "Different backup plan")
    if save:
        persist(base / FOLDER / "plan", packet)
    return dict(proof=SAMPLE, queue=QUEUE, planned=len(jobs),
                coverage=summary(packet, pairs), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
