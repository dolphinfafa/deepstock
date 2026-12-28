"""Review full issuer headings for dated listing exceptions. The command only reads earlier captures."""
from __future__ import annotations

import argparse
from datetime import date, datetime, timedelta
import json
from pathlib import Path

import httpx

from scripts.report_cn_issue_directory import (
    ISSUES, WITHDRAWN, check_entry, norm, query, selection,
)
from scripts.report_cn_monthly_listing_directory import (
    API, DEFAULT, GUARDS, LISTING, ROOT, _command_lock, check, params, persist, pin, refusal, require, size,
)
from scripts.report_cn_monthly_listing_title_coverage import (
    CANCELLED, PROOF as QUEUE, SECURITY, load,
)


SUBJECTS = (
    ("002489", "20101021", "9900015175"),
    ("002536", "20110111", "9900016931"),
    ("002611", "20110830", "9900021298"),
    ("002617", "20110920", "9900021430"),
    ("002637", "20111125", "9900021767"),
    ("002665", "20120327", "9900022236"),
    ("002672", "20120426", "gshk0008230"),
    ("002705", "20140121", "9900023005"),
    ("002833", "20161228", "9900029438"),
    ("002843", "20170120", "9900023212"),
    ("002869", "20170515", "9900030824"),
    ("002873", "20170519", "9900023814"),
    ("601360", "20120116", "9900021962"),
)
OLDER = "8b7025cc28ca2d443981562ac796cbe504c58554ab09fbaf2578a6d25a0af922"
PROOF = "91b7dfa0aad5cd2612e00e1e4353c04caa7176ca1396560578562441c597db45"
LEAD = "1fdf42b21cf7307ba60c287200a04d23f642552e39108240b22f4a247347086f"
ALIAS = "d4e2b83d5916cf80bcbaa689f9e092519b42f25626a316d8b356eeb8323d508a"
STOCK = "601360"
FOLDER = "focused-search"


def requests():
    rows = []
    for code, day, org in SUBJECTS:
        if code in WITHDRAWN:
            continue
        if code == STOCK:
            first, last = "2018-02-12", "2018-02-27"
        else:
            end = date.fromisoformat(day)
            first, last = (end-timedelta(days=12)).isoformat(), end.isoformat()
        rows.append((code, org, first, last))
    return rows


def duplicates(base):
    files = {pin(params("", a, b, i, c+","+org))+".json" for c, org, a, b in requests() for i in (1, 2)}
    return [p for directory in base.glob("cn-*/**/directory") if FOLDER not in directory.parts
            for name in files if (p := directory / name).is_file()]


def row_info(row, code, org, a, b):
    returned, path, label, stamp, nbytes, actual = row
    require((code == returned or code == STOCK and returned == "601313") and actual == org and
            type(nbytes) is int and nbytes >= 0 and SECURITY.fullmatch(path), "Unexpected issuer record")
    day = check_entry(row[:4], returned)
    require(a <= date.fromisoformat(day).isoformat() <= b, "Wrong disclosure window")
    return dict(code=returned, path=path, day=day, label=norm(label), cancelled=CANCELLED in norm(label),
                source=pin(row), org=actual, size=nbytes)


def older(base):
    _, group, _, extra, _, _, checked = selection(base)
    root = base / ISSUES / "listings"
    historic = query(root, LISTING, "2012-01-10", "2012-01-19", {})
    entry, = [r for r in historic if pin(r) == ALIAS]
    old = row_info(entry, STOCK, SUBJECTS[-1][2], "2012-01-04", "2012-01-16")
    require(old["code"] == "601313" and old["day"] == "20120113", "Unexpected old code")
    rows = [old]
    for code, day, org in SUBJECTS:
        if code in WITHDRAWN:
            end = date.fromisoformat(day)
            require(group["issuers"][code][0][5] == org, "Wrong earlier issuer")
            for row in extra[code]:
                rows.append(row_info(row, code, org, (end-timedelta(days=12)).isoformat(), end.isoformat()))
    return dict(host="server", records=rows, inputs=[pin(SUBJECTS), pin(checked), ALIAS], **GUARDS)


def origin(base):
    tagged = load(base / ROOT / "paper-queue", QUEUE)
    query_set = {r["code"]: r for r in tagged["records"]
                 if not any(t["prior"] and not t["cancelled"] for t in r["papers"])}
    require({c: r["day"] for c, r in query_set.items()} == {c: d for c, d, _ in SUBJECTS},
            "Different issuer exceptions")
    leads = query(base / ROOT / "issuer-search", LISTING, "2015-05-17", "2015-06-01", {})
    require(any(r[0] == "002536" and r[5] == SUBJECTS[1][2] and pin(r) == LEAD for r in leads),
            "Unverified historical discovery identifier")
    return query_set


def read(base, stop=11, *, client=None):
    require(stop in (1, 10, 11) and len(requests()) == 11, "Different issuer search scope")
    known = origin(base)
    root = base / ROOT / FOLDER
    records, pages, used, end = [], [], set(), None
    for code, org, first, last in requests()[:stop]:
        total, group = None, []
        for index in (1, 2):
            body, info = check(root, params("", first, last, index, code+","+org), client, len(pages))
            start = datetime.fromisoformat(info["start"])
            require(end is None or start >= end, "Overlapping directory attempts")
            end = datetime.fromisoformat(info["received"])
            pages.append(info)
            total, n = size(body, len(group), total)
            require(total <= 60, "Directory budget exceeded")
            for value in body.get("announcements") or []:
                fields = ("secCode", "adjunctUrl", "announcementTitle", "announcementTime", "adjunctSize", "orgId")
                record = row_info([value[k] for k in fields], code, org, first, last)
                require(record["path"] not in used, "Repeated issuer filing")
                used.add(record["path"])
                group.append(record)
            if len(group) == total:
                break
        require(len(group) == total, "Incomplete results")
        records.append(dict(code=code, first=first, last=last, entries=group, original=pin(known[code])))
    if stop == 11:
        keys = {p["page"] for p in pages}
        require(len(keys) == len(pages) <= 22 and keys == {p.stem for p in (root/"attempts").glob("*.json")}
                == {p.stem for p in (root/"directory").glob("*.json")}
                == {p.name[:-8] for p in (root/"directory").glob("*.json.gz")}, "Changed directory")
    return dict(host="quantitative", inputs=[QUEUE, pin(SUBJECTS), LEAD], pages=pages, records=records,
                stop=stop, **GUARDS)


def collect(base, stop):
    root = base / ROOT / FOLDER
    require(not (root/"refused.json").exists() and not duplicates(base), "Earlier refusal or query")
    root.mkdir(exist_ok=True, parents=True)
    with _command_lock(root, "focused") as acquired:
        require(acquired, "Issuer check already running")
        if stop != 1:
            read(base, 10 if stop == 11 else 1)
        def start(request):
            require(str(request.url) == API and request.method == "POST" and not (root/"refused.json").exists(),
                    "Wrong directory address or previous refusal")
        hooks = {"request": [start], "response": [lambda r: refusal(root, r)]}
        with httpx.Client(trust_env=False, follow_redirects=False, event_hooks=hooks) as client:
            return read(base, stop, client=client)


def report(base=DEFAULT.parent, *, host, save=False):
    require(host in ("server", "quantitative"), "Unexpected collection host")
    doc = older(base) if host == "server" else read(base)
    expected = OLDER if host == "server" else PROOF
    require(pin(doc) == expected, "Changed exceptions")
    if save:
        require(persist(base / ROOT / "focused-issuers", doc) == expected, "Different archived search")
    return dict(proof=expected, size=len(doc["records"]), **GUARDS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--host", required=True, choices=("server", "quantitative"))
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
