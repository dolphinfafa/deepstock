"""Report version and cutoff conflicts for all C1 development fiscal advances."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import re

from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_advanced_documents import FOLDER as DOCUMENTS, SERVER, verify_claims
from scripts.cn_public_reports import resolve
from deepstock.data.store import write_json
from scripts.cn_advanced_directory import (
    DEFAULT, EARLIER, FOLDER, GAPS, IDENTITIES, LOOKUP, MONTHS, ROLES, inventory, pin, population, require, supplement,
)
from scripts.cn_issuer_directory import metadata
from scripts.report_cn_component_catalog import fits
from scripts.report_cn_interim_comparisons import check_entry, naming, norm

CAUTION = re.compile("\u53d6\u6d88|\u8865\u5145|\u66f4\u6b63|\u53d8\u66f4|\u4f5c\u5e9f|\u64a4\u9500|\u66f4\u65b0|\u4fee\u6b63|\u4fee\u8ba2|\u8c03\u6574|\u4fee\u590d|\u52d8\u8bef|\u66f4\u6362|\u91cd\u8ff0")


FIRST = "15fa589f14496058ad48479720fbe56a22c006e78059d9514bc015e367fef161"
PAGES = "660a61abf0d0d7564f468f071b9a33bca51b15b56f3d1e3358f4f6e66b8cb063"
PAPERS = "eae6b88094dc67c15e4e10a877ef7a16c11635392cc06880737a817da1c7b818"
EXACT = {
    ("600354", "finalpage/2020-11-13/1208736043.PDF"): ("2020\u5e74\u7b2c\u4e09\u5b63\u5ea6\u62a5\u544a\u7b2c\u4e09\u5b63\u5ea6\u62a5\u544a", "20200930"),
    ("600721", "finalpage/2020-06-16/1207927085.PDF"): ("2019\u5e74\u5e74\u5ea6\u62a5\u544a\u4fee\u8ba2\u7a3f", "20191231"),
    ("601208", "finalpage/2020-10-28/1208626098.PDF"): ("601208_2020\u5e74_\u534a\u5e74\u5ea6\u62a5\u544a(\u4fee\u8ba2\u7a3f)", "20200630"),
    ("601208", "finalpage/2020-10-28/1208626100.PDF"): ("601208_2020\u5e74_\u4e09\u5b63\u5ea6\u62a5\u544a", "20200930"),
}


def selected(row, p, precise):
    key = row[0], row[1]
    if precise and key in EXACT:
        title, period = EXACT[key]
        require(norm(row[2]) == title, "Unverified exceptional title")
        return p == period
    return fits(row, p)


def releases(roll, papers, precise=True):
    periods, candidates = defaultdict(set), defaultdict(list)
    scripts = 0
    for code, period, *_ in roll:
        periods[code].add(period)
    require(papers.keys() == periods.keys(), "Unverified publisher set")
    for code, batch in sorted(papers.items()):
        for path, row in sorted(batch.items()):
            require(row[0] == code and path == row[1], "Changed public entry")
            if metadata(row[:4]):
                scripts += 1
                continue
            d = check_entry(row[:4], code)
            matches = [p for p in periods[code] if selected(row, p, precise)]
            require(len(matches) <= 1, "Ambiguous fiscal title")
            if matches:
                period, = matches
                require(period < d, "Publication incompatible with report period")
                status = naming(row)
                if status == "unmarked" and CAUTION.search(norm(row[2])):
                    status = "qualified"
                candidates[code, period].append([d, path, status, row[4]])
    return {k: sorted(v) for k, v in candidates.items()}, scripts


def relative(sequence, stamp, cut):
    """A date on or after the cutoff can never enter the visible sequence."""
    require(stamp < cut and sequence == sorted(sequence) and len({x[1] for x in sequence}) == len(sequence),
            "Unverified chronological order")
    visible = [r for r in sequence if r[0] < cut]
    exact = [r for r in visible if r[0] == stamp]
    if len(exact) > 1:
        status = "multiple"
    elif not exact:
        if not visible:
            status = "absent"
        elif visible[-1][0] < stamp:
            status = "before"
        elif stamp < visible[0][0]:
            status = "after"
        else:
            status = "between"
    elif exact[0][2] != "unmarked":
        status = exact[0][2]
    elif visible[-1][0] > stamp:
        status = "newer"
    elif visible[0][0] < stamp:
        status = "earlier"
    else:
        status = "sole"
    return status, visible


def compare(records, roll, papers, precise=True):
    full, scripts = releases(roll, papers, precise)
    rows, titles = defaultdict(dict), {}
    flags, types, equal, term_uses = Counter(), Counter(), Counter(), Counter()
    for (code, p, stamp, token), uses in sorted(roll.items()):
        entire = full.get((code, p), [])
        for cut, role, original in uses:
            state, visible = relative(entire, stamp, cut)
            equal[role] += int(any(r[0] == cut for r in entire))
            flags[state] += 1
            require(original.startswith(code + ".") and role not in rows[original, cut], "Wrong or repeated role")
            rows[original, cut][role] = [p, stamp, token, state, [r[1] for r in visible]]
            for d, path, status, size in visible:
                candidate = [code, p, d, status, size]
                require(titles.setdefault(path, candidate) == candidate and d < cut, "Unverified title reuse")
                term_uses[path] += 1
    counts = Counter()
    coverage = defaultdict(Counter)
    terms = []
    for issuer, cut, label, ref in records:
        active = rows.pop((issuer, cut))
        current = active["current"]
        expected = {"current"} if current[0][4:] == "1231" else {"current", "annual", "interim"}
        require(set(active) == (expected - {"annual"} if label == "new_gap" else expected),
                "Different dated component set")
        states = {v[3] for v in active.values()}
        types[current[3]] += 1
        if label == "new_gap":
            degree = "missing_annual"
        elif states == {"sole"}:
            degree = "all_sole"
        elif states & {"absent", "before", "after", "between"}:
            degree = "no_exact"
        else:
            degree = "versions"
        counts[degree] += 1
        coverage[label][degree] += 1
        terms.append([issuer, cut, label, ref, degree, active])
    require(not rows and len(terms) == len(records), "Unmatched issuer dates")
    return dict(records=terms, titles=titles, sources=[MONTHS, ROLES, IDENTITIES, LOOKUP, EARLIER, GAPS],
                cases=counts, histories=dict(coverage), tags=Counter(v[3] for v in titles.values()),
                metadata=scripts, uses=flags, current=types, equal=equal, visible_uses=sum(term_uses.values()),
                strategy_input_approved=False, holdout_locked=True, outcomes_examined=False, input_changes=0)

NOTICE_PAGES = "9acd5170df52620661fb46e9c9d3e9a8f0e2cb3df0ab95cbf4a158bbc5111fca"
NOTICE_ROWS = "0cd29b34d0181ddc889441a45104c5d69673d3c933d850e24e3bbdf4c1a4b858"
NOTES = {
    "1201924525": ("002639", "20150930", "2015\u5e74\u7b2c\u4e09\u5b63\u5ea6\u62a5\u544a\u66f4\u6b63\u516c\u544a"),
    "59242907": ("600580", "20101231", "\u5e74\u62a5\u66f4\u6b63\u516c\u544a"),
    "1206457842": ("002450", "20190331", "\u5173\u4e8e2019\u5e74\u7b2c\u4e00\u5b63\u5ea6\u62a5\u544a\u90e8\u5206\u8d22\u52a1\u6570\u636e\u7684\u66f4\u6b63\u516c\u544a"),
    "1204154065": ("000755", "20161231", "\u5173\u4e8e\u524d\u671f\u4f1a\u8ba1\u5dee\u9519\u66f4\u6b63\u7684\u516c\u544a"),
    "1207951257": ("002575", "20190630", "\u4f1a\u8ba1\u5dee\u9519\u66f4\u6b63\u540e\u7684\u8d22\u52a1\u62a5\u8868\u53ca\u9644\u6ce8"),
    "1207951249": ("002575", "20190630", "\u5173\u4e8e\u524d\u671f\u4f1a\u8ba1\u5dee\u9519\u66f4\u6b63\u7684\u516c\u544a"),
    "1208444767": ("002629", "20191231", "\u524d\u671f\u91cd\u5927\u4f1a\u8ba1\u5dee\u9519\u66f4\u6b63\u4e13\u9879\u8bf4\u660e\u7684\u5ba1\u6838\u62a5\u544a"),
    "1208444764": ("002629", "20191231", "\u5173\u4e8e\u516c\u53f8\u524d\u671f\u4f1a\u8ba1\u5dee\u9519\u66f4\u6b63\u53ca\u8ffd\u6eaf\u8c03\u6574\u7684\u516c\u544a"),
    "1203017866": ("002848", "20160930", "\u5ba1\u9605\u62a5\u544a"),
    "1203017865": ("002848", "20160930", "\u5ba1\u8ba1\u62a5\u544a"),
    "1203017880": ("002848", "20160930", "\u9996\u6b21\u516c\u5f00\u53d1\u884c\u80a1\u7968\u62db\u80a1\u610f\u5411\u4e66"),
    "59790401": ("601901", "20110630", "\u9996\u6b21\u516c\u5f00\u53d1\u884cA\u80a1\u80a1\u7968\u62db\u80a1\u8bf4\u660e\u4e66"),
    "59790400": ("601901", "20110630", "\u9996\u6b21\u516c\u5f00\u53d1\u884cA\u80a1\u80a1\u7968\u4e0a\u5e02\u516c\u544a\u4e66"),
}


def extra(roll, papers, notices):
    """These periods are search targets. The extra titles never count as matching reports."""
    records = {}
    for code in sorted(set(notices) | {"002639", "600580"}):
        batch = list(papers[code].values()) if code not in notices else notices[code]
        for row in batch:
            key = row[1].split("/")[-1].split(".")[0]
            if key in NOTES:
                issuer, target, title = NOTES[key]
                stamp = check_entry(row[:4], code)
                require(code == issuer and norm(row[2]) == title and target < stamp and row[1] not in records,
                        "Different supplementary notice")
                require(any(c == code and p == target and any(u[0] > stamp for u in uses)
                            for (c, p, _, _), uses in roll.items()), "Supplement outside the dated history")
                records[row[1]] = [target, code, row[4]]
    require(len(records) == len(NOTES), "Missing supplementary document")
    return records


PERIODIC = "31eba68d73c43fd5ac96f2e90ad98e770e009003f504b6d51169a25bdc704862"
COMBINED = "90e632e1fef1787fd8b257aa1c04fcf1127a91e2dfefb066380e9e9dd1f6fe42"
REMAINING = "b3e5600e1f0f7654c74bde07f437483e5222fd39d677a0d890671a911b9e3750"


def review(base):
    records, roll = population(base)
    papers, pages = inventory(base, roll)
    require(len(pages) == 423 and pin(pages) == PAGES and pin(papers) == PAPERS, "Different initial directories")
    first = compare(records, roll, papers, precise=False)
    require(pin(first) == FIRST, "Changed standard report titles")
    second = compare(records, roll, papers)
    require(pin(second) == PERIODIC, "Different dated report evidence")
    notices, proofs = supplement(base, roll)
    require(pin(notices) == NOTICE_ROWS and pin(proofs) == NOTICE_PAGES, "Unverified supplementary evidence")
    others = extra(roll, papers, notices)
    titles = dict(second["titles"])
    require(not (titles.keys() & others.keys()), "Repeated source document")
    titles.update({path: [code, p, path[10:20].replace("-", ""), "note", kb]
                   for path, (p, code, kb) in others.items()})
    require(pin(titles) == COMBINED and len(titles) == 2220, "Different public review documents")
    return first, second, titles


def split(base, titles):
    local, additional = {}, {}
    roots = [base / folder for folder in SERVER]
    for path, (code, p, stamp, _, kb) in sorted(titles.items()):
        require(path[10:20].replace("-", "") == stamp, "Wrong public publication day")
        target = local if resolve(path, roots) else additional
        target[path] = [p, code, kb]
    verify_claims(local, "server")
    require(pin(additional) == REMAINING and len(additional) == 1775, "Different cross-host document assignments")
    return local, additional


def report(base, *, save=False):
    initial, packet, titles = review(base)
    local, remote = split(base, titles)
    if save:
        require(persist(base / FOLDER / "evidence", packet) == PERIODIC, "Unstable dated title evidence")
        dest = base / DOCUMENTS
        dest.mkdir(exist_ok=True, parents=True)
        for kind, rows in (("server", local), ("public", remote), ("sources", titles)):
            path = dest / (kind + ".json")
            if not path.exists():
                write_json(path, rows)
            require(json.loads(path.read_bytes()) == rows, "Different retained public metadata")
    return dict(proof=PERIODIC, inventory=COMBINED, original=initial["cases"], documents=len(titles),
                reports=len(packet["titles"]), local=len(local), other=len(remote),
                **{k: v for k, v in packet.items() if k not in ("records", "titles", "sources")})


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
