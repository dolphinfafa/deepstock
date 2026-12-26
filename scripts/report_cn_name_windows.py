"""Reconstruction of the 72 dated name windows. No imputation of treatment or availability."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
import gzip
from hashlib import sha256
import json
from pathlib import Path
import re

from deepstock.data.cn_panel import Archive
from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_panel_inputs import DEFAULT, reference, requests_for
from scripts.capture_cn_status_history import HOME
from scripts.cn_public_reports import collect, resolve
from scripts.report_cn_component_catalog import DOCUMENTS, roots
from scripts.report_cn_correction_evidence import pin
from scripts.report_cn_daily_conflicts import REGISTER
from scripts.report_cn_filing_checks import ISSUER_SHA
from scripts.report_cn_halt_memos import HALTS
from scripts.report_cn_interim_comparisons import API, check_entry, extract, norm, pinned
from scripts.report_cn_panel_admission import verified_manifests
from scripts.report_cn_statement_evidence import URL, require
from scripts.report_cn_status_evidence import evidence_tables
from scripts.report_cn_vintage_bridge import EVIDENCE

INDEX = "5fd84f9aa66290746b420f71c85abc425409cb8a10ab131fa41a9594d04b3b5d"
REQUESTS = "feb5277e4bf4753f68f509fa9c8bc506d79d65bc75c2219e8c26dc91a5d5c4a9"
READINGS = "a32425194049003f32cd726d2ece31554c72e01d90db3283674fd165ca77c0b0"
NAMES = "name-windows"


def window(day):
    d = date.fromisoformat(day)
    first = max(date(2010, 1, 1), d - timedelta(days=21))
    last = min(date(2020, 12, 31), d + timedelta(days=42))
    return first.isoformat() + "~" + last.isoformat()


def key(symbol, day):
    return "st/" + symbol[:6] + "/" + day


def replay(folder, notices):
    index = pinned(folder / "notice-index.json", INDEX)
    links = pinned(folder / "notice-association.json", READINGS)
    groups = defaultdict(list)
    for f in (folder / "raw").glob("*/*.json"):
        meta = json.loads(f.read_bytes())
        q = meta["params"]
        if isinstance(q, dict) and q.get("stock") and not q["category"] and not q["searchkey"]:
            groups[q["stock"].split(",")[0], q["seDate"]].append((int(q["pageNum"]), meta["captured"], f))
    receipts, results, companies, paths = [], {}, {}, set()
    for symbol, day in sorted(notices):
        code = symbol[:6]
        ident = key(symbol, day)
        target = window(day)
        rows, total, pages = [], None, 0
        orgs = {str(r["orgId"]) for r in index[ident]}
        require(len(orgs) == 1, "Multiple issuer organizations")
        org = next(iter(orgs))
        require(companies.setdefault(code, org) == org, "Changed issuer organization")
        for i, stamp, f in sorted(groups[code, target]):
            meta = json.loads(f.read_bytes())
            q = dict(category="", column="szse", isHLtitle="false", pageNum=str(i), pageSize="30", plate="",
                     seDate=target, searchkey="", secid="", sortName="", sortType="", stock=code + "," + org,
                     tabName="fulltext", trade="")
            raw = gzip.decompress(f.with_name(f.name + ".gz").read_bytes())
            require(meta["url"] == API and meta["params"] == q and sha256(raw).hexdigest() == meta["sha256"]
                    and datetime.fromisoformat(stamp).utcoffset() is not None, "Changed issuer receipt")
            receipts.append([ident, pin(q), meta["http"], meta["sha256"], stamp])
            if meta["http"] == 504:
                continue
            require(meta["http"] == 200 and i == pages + 1, "Incomplete issuer pages")
            reply = json.loads(raw)
            pages += 1
            if total is None:
                total = reply["totalAnnouncement"]
            require(total == reply["totalAnnouncement"], "Changed result count")
            rows.extend(reply["announcements"] or [])
        require(rows == index[ident] and total == len(rows), "Different name evidence")
        evidence = []
        for r in rows:
            row = [r["secCode"], r["adjunctUrl"], r["announcementTitle"], r["announcementTime"]]
            d = check_entry(row, code)
            t = date.fromisoformat(d).isoformat()
            require(target[:10] <= t <= target[-10:] and str(r["orgId"]) == org and norm(r["secName"])
                    and row[1] not in paths and r["adjunctType"] == "PDF", "Identity or duplicate issuer record")
            paths.add(row[1])
            evidence.append(dict(day=d, name=norm(r["secName"]).upper(), title=r["announcementTitle"],
                                 path=row[1], kb=r["adjunctSize"]))
        own = notices[symbol, day]["source"].removeprefix(URL)
        require(own in links[ident] and own in {r["path"] for r in evidence if r["day"] == day},
                "Missing previously reviewed filing")
        results[symbol, day] = evidence
    require(pin(receipts) == REQUESTS and len(companies) == 69 and len(paths) == 2016 and len(results) == 72,
            "Changed publication history")
    return results


def name_at(rows, day):
    active = [r for r in rows if r["start_date"] <= day <= (r["end_date"] or "99991231")]
    require(len(active) == 1 and active[0]["ann_date"] and active[0]["name"], "Ambiguous name interval")
    row = active[0]
    return [norm(row["name"]).upper(), row["ann_date"], row["start_date"]]


def primary(source, changes):
    archive = Archive(source)
    days, names, refs = reference(archive, "development")
    versions, pins = verified_manifests(source, "development", ["issuers"], days, names, refs)
    require(pins["issuers"]["versions_sha256"] == ISSUER_SHA, "Unverified issuer versions")
    selected = {r["symbol"] for r in changes}
    tables = {}
    for req in requests_for("issuers", "development", days, names):
        c = req.params.get("ts_code")
        if req.api == "namechange" and c in selected:
            values, version = archive.read(req)
            require(versions[req.key] == version and all(r["ts_code"] == c for r in values), "Wrong name history")
            tables[c] = values
    require(selected == tables.keys(), "Unverified issuer identity")
    names = {}
    for entry in changes:
        c, d = entry["symbol"], entry["day"]
        previous = days[days.index(d) - 1]
        old, new = [name_at(tables[c], x) for x in (previous, d)]
        require(old[1] < previous and new[1] == d and new[2] == d, "Different timing of unknown name")
        names[c, d] = dict(previous=old, proposed=new)
    return names


def select(records, day, own):
    """Use one fixed documentary opportunity on each side. A missing date has no substitute."""
    eligible = [r for r in records if "\u516c\u544a" in r["title"] and 0 < r["kb"] <= 2048]
    before = [r for r in eligible if r["day"] < day]
    after = [r for r in eligible if r["day"] > day]
    primary = [r for r in records if r["day"] == day and r["path"] == own]
    require(len(primary) == 1, "Ambiguous prior assessment")
    def last(entries):
        return min(entries, key=lambda r: (-int(r["day"]), r["path"])) if entries else None

    return dict(before=last(before), on=primary[0], after=last(after))


def index(base):
    original = base / EVIDENCE.name
    evidence = base / HOME.name / "review" / (REGISTER + ".json.gz")
    stored = json.loads(gzip.decompress(evidence.read_bytes()))
    require(pin(stored) == REGISTER and stored["source"] == ISSUER_SHA, "Changed control register")
    notices, *_ = evidence_tables(evidence=original)
    documents = replay(original, notices)
    names = primary(base / DEFAULT.name, stored["changes"])
    ordered = []
    for entry in stored["changes"]:
        c, day = entry["symbol"], entry["day"]
        old, new = names[c, day]["previous"][0], names[c, day]["proposed"][0]
        selection = select(documents[c, day], day, notices[c, day]["source"].removeprefix(URL))
        ordered.append(dict(symbol=c, day=day, old=old, new=new, prior_time=names[c, day]["previous"][1],
                            mature=entry["mature_month_end"], notice=entry["assessment"], selection=selection,
                            controls=[entry[p]["other"] for p in ("previous", "current", "following")],
                            history=documents[c, day]))
    return ordered

WINDOWS = "c38d5da397bdf0d5f0fdfb5fd953549949dde36d54bdafa09e52bd5e20d49507"
LIST = "65e1448a2d83c8296444461e3f8870066a0dcf1ea85e225a02e49775b6ba56dc"
PRINTED = "d26682945bed61d7a3a41ae06e2f618b729c204d7bea600b60ec699577350f3e"


def sources(base):
    return [*roots(base), base / DOCUMENTS, base / HALTS, base / HALTS / "supplement"]


def documents(base, rows, fetch):
    paths = sorted(set(x["path"] for r in rows for x in r["selection"].values() if x))
    require(len(paths) == 207 and pin(paths) == LIST and pin(rows) == WINDOWS, "Changed name comparison")
    root = base / HOME.name / NAMES
    evidence = collect(paths, root, sources(base), "names", fetch=fetch)
    return evidence, paths


def relation(name, old, new):
    if not name:
        return "empty"
    if name == old == new:
        return "same"
    if name == old:
        return "prior"
    if name == new:
        return "proposed"
    return "other"


def publication_day(records, target, old, new):
    groups = defaultdict(set)
    for r in records:
        if r["day"] == target:
            group = "on"
        else:
            group = "before" if r["day"] < target else "after"
        groups[group].add(r["name"])
    labels = {}
    for group in ("before", "on", "after"):
        actual = groups[group]
        labels[group] = "multiple" if len(actual) > 1 else relation(next(iter(actual), ""), old, new)
    return labels


def timeline(row):
    records, old, new, day = row["history"], row["old"], row["new"], row["day"]
    observed = sorted({d["day"] for d in records if d["name"] == new})
    first = "unchanged" if new == old else ("absent" if not observed else
                                          "prior" if observed[0] < day else "on" if observed[0] == day else "later")
    return dict(first=first, group=publication_day(records, day, old, new),
                first_record=observed[0] if observed else None, using_name=len(observed))


def planned(rows):
    def measure(items):
        obs = [timeline(x) for x in items]
        return dict(days=len(items), observed=Counter(x["first"] for x in obs),
                    directory={k: Counter(x["group"][k] for x in obs) for k in ("before", "on", "after")})
    return dict(all=measure(rows), mature=measure([x for x in rows if x["mature"]]),
                proposal=measure([x for x in rows if x["notice"] == "decision_or_proposal"]),
                transitions=measure([x for x in rows if x["controls"][0] != x["controls"][-1]]))

CODE = re.compile(r"(?:\u8bc1\u5238|\u80a1\u7968)\u4ee3\u7801:([0-9]{6})(?![0-9])")
LABEL = re.compile(r"(?:\u8bc1\u5238|\u80a1\u7968)\u7b80\u79f0:([*A-Z0-9\u4e00-\u9fff]{2,10}?)(?=(?:\u516c\u544a|\u4e34\u65f6\u516c\u544a|\u7f16\u53f7|\u4e34\u65f6\u7f16\u53f7|\u80a1\u7968\u4ee3\u7801|\u8bc1\u5238\u4ee3\u7801|\u503a\u5238\u4ee3\u7801|[,;\u3002]))")
ANCHORS = ("before", "on", "after")


def heading(page, code):
    text = norm(page).upper()[:180]
    codes = CODE.findall(text)
    labels = set(LABEL.findall(text))
    if not codes:
        return "no_code", None
    if set(codes) != {code}:
        return "other_or_multiple_codes", None
    if len(labels) != 1:
        return "ambiguous" if labels else "unreadable", None
    return "identified", labels.pop()


def check_pdf(path, source, expected, row):
    file, revision = resolve(path["path"], source)
    require(revision == expected, "Unexpected name notice")
    first = extract(file)[0]
    label, name = heading(first, row["symbol"][:6])
    return dict(sha256=revision, day=path["day"], label=label,
                name=relation(name, row["old"], row["new"]) if name else "unverified",
                directory=relation(path["name"], row["old"], row["new"]),
                same_as_directory=bool(name and name == path["name"]),
                header_sha256=sha256(norm(first)[:180].encode()).hexdigest())


def profile(rows):
    def summarize(selected):
        result = {}
        for anchor in ANCHORS:
            group = [r["checks"][anchor] for r in selected if r["checks"][anchor]]
            readable = [x for x in group if x["label"] == "identified"]
            result[anchor] = dict(chosen=len(group), verified=len(readable),
                                  agree=sum(x["same_as_directory"] for x in readable),
                                  printed=Counter(x["name"] for x in group),
                                  labels=Counter(x["label"] for x in group))
        return result
    return dict(all=summarize(rows), mature=summarize([r for r in rows if r["mature"]]),
                proposal=summarize([r for r in rows if r["notice"] == "decision_or_proposal"]),
                transitions=summarize([r for r in rows if r["controls"][0] != r["controls"][2]]))


def review(base, rows, inventory):
    root = base / HOME.name / NAMES
    paths = json.loads((root / "manifests/names.json").read_bytes())["records"]
    require(pin(paths) == inventory, "Changed name inventory")
    results = []
    for r in rows:
        checks = {}
        for k, doc in r["selection"].items():
            checks[k] = check_pdf(doc, [*sources(base), root], paths[doc["path"]], r) if doc else None
        results.append(dict(symbol=r["symbol"], day=r["day"], notice=r["notice"], mature=r["mature"],
                            controls=r["controls"], timeline=timeline(r), checks=checks))
    return dict(evidence=inventory, statuses=REGISTER, issuer_inputs=WINDOWS, pages=REQUESTS,
                results=results, holdout_locked=True, outcomes_examined=False, strategy_input_approved=False)


def report(base, *, fetch=False, save=False):
    rows = index(base)
    inventory, paths = documents(base, rows, fetch)
    summary = dict(directory=planned(rows), count=len(paths), receipts=inventory, holdout_locked=True,
                   outcomes_examined=False, strategy_input_approved=False, input_changes=0)
    if fetch:
        require(not save, "Review existing documents before saving a classification")
        return summary
    require(inventory == PRINTED, "Unreviewed issuer inventory")
    packet = review(base, rows, inventory)
    if save:
        persist(base / HOME.name / NAMES / "review", packet)
    return dict(summary, profile=profile(packet["results"]), checks=pin(packet))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument("--fetch", action="store_true")
    mode.add_argument("--save", action="store_true")
    args = cli.parse_args()
    print(json.dumps(report(args.base, fetch=args.fetch, save=args.save), sort_keys=True))
