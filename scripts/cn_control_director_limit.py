"""Identify multiple director restrictions and decline to equate a quota with tradable shares."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re

from scripts.cn_control_availability import detailed_document, integer, review
from scripts.cn_control_publication_balance import (
    DEFAULT, ENGINES, EVENTS, INDEX, PROOF as NOTICE, RELEASE, ROOT as PRIOR, SAFETY, TABLES, apply, assignments,
    before, intervals, load, local, norm, persist, pin, require, stores, verify,
)


ROOT = "cn-control-director-20261228"
FISCAL, HALF = "63868852", "62972804"
POSTED, LISTED, MAIN, ADVISER = EVENTS["march"]
PROOF = "91e0639b0fc97cd6f10d899910ab710f219ef41696448b51448b3325c3ae3273"
NUMBER = r"([1-9][0-9]{0,2}(?:,[0-9]{3})+)"
HEADS = ("\u80a1\u4e1c\u540d\u79f0", "\u80a1\u4e1c\u6027\u8d28", "\u62a5\u544a\u671f\u672b\u6301\u80a1\u6570\u91cf", "\u6301\u6709\u6709\u9650\u552e\u6761\u4ef6\u7684\u80a1\u4efd\u6570\u91cf", "\u6301\u6709\u65e0\u9650\u552e\u6761\u4ef6\u7684\u80a1\u4efd\u6570\u91cf")
TRANSFER = "\u6bcf\u5e74\u8f6c\u8ba9\u7684\u80a1\u4efd\u4e0d\u5f97\u8d85\u8fc7\u5176\u6240\u6301\u6709"
METHODS = ("nominal", "actual", "annual", "annual_net", "notice", "notice_net")


def register(company, adviser):
    require(len(company) == len(adviser) == 9 and all(a[1:4] == b[1:4] for a, b in zip(
        company[1:-1], adviser[1:-1], strict=True)), "Different shareholder list")
    parties = adviser[1:-1]
    require(len({v[1] for v in parties}) == 7 and all(v[1] for v in parties)
            and all(r[3] == r[4] and not r[-1] for r in parties[1:]), "Changed other holders")
    name = parties[0][1]
    owned, available = [integer(x) for x in parties[0][3:5]]
    match = re.fullmatch("\u8d28\u62bc\u51bb\u7ed3"+NUMBER+"\u80a1", parties[0][-1])
    require(match and 0 < available < owned and integer(match[1])+available == owned, "Mismatched pledge amount")
    other = sum(integer(v[3]) for v in parties[1:])
    require(other > 0 and integer(adviser[-1][3]) == owned+other and integer(adviser[-1][4]) == available+other,
            "Unbalanced shareholder amounts")
    return name, owned, available, other


def printed(name, issuer, adviser):
    company, note, professional = norm(issuer[1]), norm(issuer[2]), norm(adviser[1])
    require("\u62c5\u4efb\u516c\u53f8\u8463\u4e8b\u7684"+name+"\u9664\u524d\u8ff0\u9501\u5b9a\u671f\u5916" in company and TRANSFER+"\u516c\u53f8\u80a1\u4efd\u603b\u6570\u768425%" in company
            and "\u8463\u4e8b\u957f"+name in professional and TRANSFER+"\u53d1\u884c\u4eba\u80a1\u4efd\u603b\u6570\u768425%" in professional,
            "Missing role or annual transfer clause")
    amount = re.findall(re.escape(name)+"\u6301\u6709\u516c\u53f8\u80a1\u4efd\u603b\u6570\u4e3a([0-9,]+)\u80a1", note)
    require(len(amount) == 1 and TRANSFER+"\u516c\u53f8\u80a1\u4efd\u603b\u6570\u768425%" in note, "Unconfirmed total holding")
    return integer(amount[0])


def year_end(name, text):
    require(text.count(name) == 1, "Ambiguous year-end holder")
    head, body = text.split(name)
    labels = norm(head)
    require(all(labels.count(k) == 1 for k in HEADS), "Unconfirmed annual header")
    row = re.match(r"\s*\u5883\u5185\u81ea\u7136\u4eba\s+[0-9]+\.[0-9]{2}%\s+"+NUMBER+r"\s+0\s+"+NUMBER+r"\s+"+NUMBER+
                   r"\s+\u8d28\u62bc\s+"+NUMBER+r"(?=\s|$)", body)
    require(row, "Unverified first holder row")
    total, limited, open_class, pledged = [integer(k) for k in row.groups()]
    require(total == limited + open_class and 0 < pledged <= total, "Annual class mismatch")
    return total, limited, open_class, pledged


def alternatives(owned, available, other, gross, fiscal):
    total, limited, opened, pledged = fiscal
    require(total == limited+opened and total > gross > owned == limited and pledged != owned-available
            and 0 < available < gross//4 and other > 0 and gross > 1000, "Different holdings or pledge basis")
    quarter = (total+2)//4
    direct = (gross+2)//4
    quantities = dict(nominal=owned, actual=available, annual=quarter, annual_net=quarter-opened,
                      notice=direct, notice_net=direct-(gross-owned))
    require(all(0 < n <= owned for n in quantities.values()), "Outside release amounts")
    return {k: qty+other for k, qty in quantities.items()}


def make(openings, releases):
    result = {}
    require(set(openings) == {"june", "december", "march"} and set(releases) == set(METHODS),
            "Incomplete set of planned cases")
    for key, (day, row) in openings.items():
        for method, value in releases.items():
            published = max(POSTED, day, openings["december"][0] if method.startswith("annual") else POSTED)
            result[key+"/"+method] = dict(day=published, markers=intervals(apply(row, value)["open"]))
    return result


def inspect(base):
    historical, facts = verify(base)
    previous = load(base / PRIOR / "published-balance", NOTICE)
    stated = load(base / PRIOR / "listing-amounts", RELEASE)["events"]["march"]
    require(pin(historical) == TABLES and previous["inputs"] == [RELEASE, TABLES], "Changed opening sources")
    roots, docs = stores(base), assignments(base, False)
    texts = load(base / PRIOR / "readings-index", INDEX["complete"])["records"]
    scans, tables = {}, {}
    for n in (MAIN, ADVISER, FISCAL):
        path, = [p for p in texts if Path(p).stem == n]
        data, stamp = local(base, path, docs[path], roots)
        require(stamp == texts[path]["text"] and all(texts[path][k] == v for k, v in review(data).items()),
                "Different archived report")
        scans[n] = data["pages"]
        if n != FISCAL:
            flags, _, _, tables[n] = detailed_document(base, roots, path, docs[path], texts[path], LISTED)
            require(stated["documents"][n] == flags, "Original release table changed")
    name, owned, available, others = register(tables[MAIN], tables[ADVISER])
    findings = [(printed(name, scans[MAIN][engine], scans[ADVISER][engine]),
                 year_end(name, scans[FISCAL][engine][37]), before("".join(scans[MAIN][engine]))) for engine in ENGINES]
    require(len(findings) == 2 and findings[0] == findings[1], "Shareholder readings differ")
    gross, fiscal, march = findings[0]
    amounts = alternatives(owned, available, others, gross, fiscal)
    days = {n: historical["records"][n]["day"] for n in (HALF, FISCAL)}
    require(days[HALF] < POSTED < LISTED < days[FISCAL] == "20140419", "Changed publication order")
    openings = {"june": (days[HALF], facts[HALF][1]), "december": (days[FISCAL], facts[FISCAL][1]),
                "march": (POSTED, march)}
    checks = make(openings, amounts)
    require(all(checks["march/"+k]["markers"] == previous["records"][k]["markers"] for k in ("nominal", "actual")),
            "Changed old pre-release cases")
    return dict(host="quantitative", inputs=[TABLES, NOTICE, RELEASE], documents=[MAIN, ADVISER, FISCAL],
                holder_rows=7, equal_other_rows=6, gross_differs=True, pledged_differs=True, methods=checks, **SAFETY)


def report(base=DEFAULT.parent, *, save=False):
    data = inspect(base)
    require(pin(data) == PROOF, "Changed shareholder arithmetic")
    if save:
        persist(base / ROOT / "terms", data)
    return dict(proof=PROOF, methods=len(data["methods"]), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
