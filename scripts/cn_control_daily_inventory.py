"""Freeze the remaining original positive days after subtracting dated comparison receipts."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from scripts.capture_cn_status_history import SPANS, query, read_record
from scripts.capture_cn_turnover_controls import (
    CLIENT, FIELDS, HOME, PINS, SCOPE, task,
)
from scripts.report_cn_control_histories import (
    CANDIDATES, DEFAULT, LABELS, PAIRED, POSITIVE, PROOF as HISTORY, ROOT, SAFETY, batches, load, pair_check, pairing,
    persist, pin, primary, require,
)


INVENTORY = "0cc843684d6d65aa6931c5921d07372d2fbb0df421c0571e41ff8a39d1ec8459"


def blocks(calendar, include):
    require(len(set(calendar)) == len(calendar) and calendar == sorted(calendar) and include <= set(calendar),
            "Invalid or duplicated daily scope")
    answer = []
    previous = False
    for d in calendar:
        if d in include:
            if not previous:
                answer.append([])
            answer[-1].append(d)
        previous = d in include
    return answer


def status(home, code, days):
    previous = json.loads((home / "manifests/development.json").read_bytes())
    source = previous["responses"]
    require(previous["complete"] and previous["sha256"] == PINS["development"] == pin(source)
            and not previous["strategy_input_approved"], "Different status receipts")
    history = {}
    for span in SPANS:
        if span[0].replace("-", "") > days[-1] or span[1].replace("-", "") < days[0]:
            continue
        req = query(code, span)
        saved, sha = read_record(home, req, source[pin(req)])
        require(not saved.keys() & history.keys() and sha == source[pin(req)], "Overlapping status scope")
        history.update(saved)
    require(set(days) <= history.keys(), "Missing earlier status")
    return {d: history[d] for d in days}


def split(days, intervals, early, flags):
    selected, positive = set(), []
    for group, left, right, n in intervals:
        subset = [day for day in days if left <= day <= right]
        require(n == len(subset) and not selected.intersection(subset), "Broken source period")
        selected.update(subset)
        if group == LABELS[POSITIVE]:
            positive.extend(subset)
    require(len(selected) == len(days) and early <= set(positive), "Lost inventory observation")
    tradable = {day for day in positive if flags[day][0] == "1"}
    require(early <= tradable, "Original comparison changed status")
    free = tradable - early
    windows = blocks(days, free)
    return dict(sessions=len(days), positive=len(positive), other_status=len(positive)-len(tradable),
                held=len(early), remaining=len(free), blocks=windows)


def requests(packet, first):
    labels = sorted(packet["records"])
    require(labels == sorted(CANDIDATES) and all(packet["records"][c]["blocks"] for c in labels),
            "Unexpected issuer or missing initial request")
    rounds = [(c, packet["records"][c]["blocks"][0]) for c in labels]
    if not first:
        rounds.extend((c, dates) for c in labels for dates in packet["records"][c]["blocks"][1:])
    require(len({(c, d) for c, dates in rounds for d in dates}) == sum(len(v) for c, v in rounds),
            "Requests would repeat daily keys")
    return rounds


def inspect(base):
    prior = load(base / ROOT / "daily", HISTORY)
    pairs, calendar = pairing(base)
    second, metadata = batches(base, pairs, calendar)
    first, dates = primary(base, pairs)
    require(calendar == dates and pin(pair_check(first, second, calendar, metadata)) == PAIRED,
            "Changed paired ledger")
    by_code = {}
    for c, (left, stop) in CANDIDATES.items():
        days = [d for d in dates if left <= d <= stop]
        facts = prior["records"][c]
        flags = status(base / HOME.name, c, days)
        old = {d for d, code in second if code == c}
        require(old == {row["day"] for row in facts["comparisons"]}, "Lost prior comparison days")
        by_code[c] = dict(split(days, facts["states"], old, flags), statuses=pin(flags))
    packet = dict(host="server", inputs=[HISTORY, PAIRED, SCOPE, PINS["development"], CLIENT],
                  fields=FIELDS, records=by_code, **SAFETY)
    packet["requests"] = pin([task(c, t) for c, t in requests(packet, False)])
    return packet


def counts(packet):
    rows = requests(packet, False)
    return dict(issuers=len(packet["records"]), calls=len(rows), maximum=max(len(v) for _, v in rows),
                first=sum(len(v) for _, v in requests(packet, True)),
                **{k: sum(r[k] for r in packet["records"].values())
                   for k in ("sessions", "positive", "other_status", "held", "remaining")})


def report(base=DEFAULT.parent, *, save=False):
    data = inspect(base)
    require(pin(data) == INVENTORY, "Changed comparison inventory")
    if save:
        persist(base / ROOT / "daily-list", data)
    return dict(proof=INVENTORY, counts=counts(data), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
