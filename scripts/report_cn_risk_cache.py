"""Compare a fixed list of historical unknowns against the retained flag cache on Windows only."""
from __future__ import annotations

import argparse
from bisect import bisect_left
from collections import Counter, defaultdict
from datetime import date
import gzip
import hashlib
import json
from pathlib import Path
import re
import sys

from deepstock.data.store import DataQualityError, ROOT, digest
from scripts.audit_qmt_status_cache import CACHE, CAPTURE, LABELS, PINS, audit

REVIEW = "799054171c2e0bf818021917ce673e60ef324a788e2aa69e6a1db442bdcba58e"
QUERY = "2318a34bf950bd4b37bad6d6b0696c45ac2483b8a2edc9307d59f2e92fe9adb1"


def require(test, note):
    if not test:
        raise DataQualityError(note)


def fingerprint(data):
    return hashlib.sha256(json.dumps(data, ensure_ascii=True, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def prepare(base):
    """Only run this step on the verified source host. Omit all provider records from the request."""
    from scripts.capture_cn_status_history import HOME
    from scripts.report_cn_correction_evidence import pin
    from scripts.report_cn_daily_conflicts import REGISTER

    review = json.loads(gzip.decompress((base / HOME.name / "review" / (REGISTER + ".json.gz")).read_bytes()))
    require(pin(review) == REVIEW == REGISTER and review["holdout_locked"] and not review["strategy_input_approved"]
            and not review["outcomes_examined"], "Unverified daily risk review")
    retained = [r for r in review["spans"] if "unknown" in r["issues"]]
    require(len(retained) == 1496 and all(r["first"] == r["last"] and r["length"] == 1
            and r["symbol"] == r["code"] and r["primary"] == "unknown" for r in retained), "Different status sample")
    listing = sorted([r["symbol"], r["first"]] for r in retained if r["listings"] == 1)
    later = {(r["symbol"], r["first"]) for r in retained if not r["listings"]}
    groups = defaultdict(list)
    for record in review["changes"]:
        code, day = record["symbol"], record["day"]
        a, b, c = [record[k] for k in ("previous", "current", "following")]
        require((code, day) in later and a and b and c and b["day"] == day and b["primary"] == "unknown"
                and a["primary"] == a["other"] and c["primary"] == c["other"]
                and a["day"] < day < c["day"], "Changed risk interval")
        signature = tuple(r["other"] for r in (a, b, c))
        require(set(signature) <= {"normal", "warning"}, "Missing secondary control")
        groups[record["mature_month_end"], *signature].append([code, a["day"], b["day"], c["day"]])
    labels = sorted(groups)
    request = dict(listing=listing, groups=[sorted(groups[k]) for k in labels])
    return request, labels


def validate(request):
    listing = request["listing"]
    windows = [case for group in request["groups"] for case in group]
    keys = [(s, d) for s, d in listing] + [(s, d) for s, _, d, _ in windows]
    require(len(listing) == 1424 and len(windows) == 72 and len(set(keys)) == 1496
            and len({s for s, *_ in windows}) == 69 and all(a < b < c for _, a, b, c in windows)
            and fingerprint(request) == QUERY, "Only the fixed historical status request may run")
    for symbol, *days in listing + windows:
        require(re.fullmatch(r"(?:[0-9]{6})\.(?:SZ|SH)", symbol) and all(
            "20100101" <= d <= "20201231" and date.fromisoformat(d).strftime("%Y%m%d") == d for d in days),
            "Wrong exchange or date")
    return {r[0] for r in listing + windows}, max(d for _, *days in listing + windows for d in days)


def dated(raw, symbols, last):
    records = defaultdict(list)
    for line in raw.decode("ascii").splitlines():
        values = line.split(",")
        code = values[0]
        if code not in symbols:
            continue
        require(len(values) == 5 and values[1] == code and not values[4], "Unexpected change record")
        day, flag = values[2:4]
        require(re.fullmatch(r"[0-9]{8}", day), "Invalid change timestamp")
        if day > last:
            continue
        try:
            date.fromisoformat(day)
        except ValueError:
            raise DataQualityError("Invalid change day") from None
        require(flag in LABELS and (not records[code] or records[code][-1][0] < day), "Unordered or unknown change")
        records[code].append((day, flag))
    return records


def state(changes, day):
    """The boundary is never included in a strictly earlier observation."""
    position = bisect_left(changes, (day, ""))
    before = LABELS[changes[position - 1][1]] if position else "absent"
    same = position < len(changes) and changes[position][0] == day
    return before, LABELS[changes[position][1]] if same else "none"


def summarize(request, histories):
    def stats(rows):
        return dict(total=len(rows), previous=Counter(v for v, _ in rows),
                    boundary=Counter(t for _, t in rows), pairs=Counter(v + "_" + t for v, t in rows))

    listing = [state(histories.get(s, []), d) for s, d in request["listing"]]
    groups = []
    results = []
    for i, group in enumerate(request["groups"]):
        series = [[state(histories.get(code, []), d) for d in days] for code, *days in group]
        columns = list(zip(*series, strict=True))
        require(len(columns) == 3, "Missing transition controls")
        groups.append(dict(group=i, previous=stats(columns[0]), current=stats(columns[1]), following=stats(columns[2])))
        results.append(series)
    return dict(listing=stats(listing), groups=groups, evidence=fingerprint((listing, results)))


def report(request, root=ROOT):
    symbols, last = validate(request)
    run = root / "artifacts/qmt-vip" / CAPTURE
    prior = audit(run)
    file = run / CACHE
    raw = file.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == PINS[CACHE] == prior["post_capture_sha256"] == digest(file),
            "Different cache after original verification")
    histories = dated(raw, symbols, last)
    return dict(sample=QUERY, original=prior["sample_sha256"], cache=PINS[CACHE], **summarize(request, histories),
                dates_through=last, distinct_codes=len(symbols), retrospective_only=True, new_logins=0,
                input_changes=0, outcomes_examined=False, strategy_input_approved=False, holdout_locked=True)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--prepare", type=Path)
    opts = cli.parse_args()
    if opts.prepare:
        query, _ = prepare(opts.prepare)
        validate(query)
        print(json.dumps(query, sort_keys=True, separators=(",", ":")))
    else:
        print(json.dumps(report(json.load(sys.stdin)), sort_keys=True))
