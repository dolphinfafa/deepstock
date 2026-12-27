"""Review physical endpoints in unambiguously ruled ordinary periodic share tables."""
from __future__ import annotations

import argparse
from collections import Counter
from decimal import Decimal
import json
from pathlib import Path
import re

from scripts.cn_paired_share_readings import assignments, local, norm
from scripts.cn_paired_table_rules import (
    DEFAULT, ENGINES, EVIDENCE, HOST, LOCATION, PUBLICATIONS, ROOT, SAFETY, cells, load, persist, physical, pin,
    require, resolve, stores,
)


ROLE = {
    "limited": r"\u4e00[\u3001.]\u6709\u9650\u552e\u6761\u4ef6(?:\u6d41\u901a)?\u80a1\u4efd",
    "open": r"\u4e8c[\u3001.]\u65e0\u9650\u552e\u6761\u4ef6(?:\u6d41\u901a)?\u80a1\u4efd",
    "domestic": r"1[\u3001.]\u4eba\u6c11\u5e01\u666e\u901a\u80a1",
    "inside": r"2[\u3001.]\u5883\u5185\u4e0a\u5e02\u7684?\u5916\u8d44\u80a1",
    "outside": r"3[\u3001.]\u5883\u5916\u4e0a\u5e02\u7684?\u5916\u8d44\u80a1",
    "other": r"4[\u3001.]\u5176\u4ed6",
    "issued": r"\u4e09[\u3001.](?:\u666e\u901a\u80a1)?\u80a1\u4efd\u603b\u6570",
}
FIELDS = {"limited", "open", "domestic", "issued"}
VIEWS = {"before": (1, 2), "after": (8, 9)}
INTEGER = re.compile(r"(?:0|[1-9][0-9]*|[1-9][0-9]{0,2}(?:,[0-9]{3})+)")
MISSING = {"", "-", "\u2014", "--"}
CONFIRMED = "eeb757081571e60d2860129c614eb0d4ad23b461a352e0d241856baba75c207a"


def caption(row):
    return "\u672c\u6b21\u53d8\u52a8\u524d" in "".join(row[1:3]) and "\u672c\u6b21\u53d8\u52a8\u540e" in "".join(row[8:10])


def headers(table):
    return [i for i, row in enumerate(table) if i and len(row) == 10 and caption(table[i-1])
            and all(row[n] == "\u6570\u91cf" and row[f].startswith("\u6bd4\u4f8b") for n, f in VIEWS.values())]


def identify(rows, start):
    result = {}
    for n, row in enumerate(rows[start+1:], start+1):
        for key, rx in ROLE.items():
            if re.fullmatch(rx, row[0]):
                if key in result:
                    return {}
                result[key] = n
    keys = [k for k in ROLE if k in result]
    if list(result) != keys or not FIELDS <= result.keys():
        return {}
    return result


def integer(text):
    if not INTEGER.fullmatch(text):
        return None
    return int(text.replace(",", ""))


def ratio(text, amount, total):
    value = text.removesuffix("%")
    if text in MISSING:
        return "missing"
    if amount is None or not total or not re.fullmatch(r"\d{1,3}(?:\.\d{1,6})?", value):
        return "unverified"
    scale = 10**len(value.partition(".")[2])
    tick = int(Decimal(value)*scale)
    return "agrees" if 0 <= tick <= 100 * scale and abs(100*amount*scale - total*tick)*2 <= total else "different"


def endpoint(table, located, state):
    q, pct = VIEWS[state]
    counts = {k: integer(table[i][q]) for k, i in located.items()}
    total, limited, opened, local = [counts[k] for k in ("issued", "limited", "open", "domestic")]
    complete = all(v is not None for v in (total, limited, opened, local))
    invalid = [k for k, i in located.items() if counts[k] is None and table[i][q] not in MISSING]
    ratios = {k: ratio(table[i][pct], counts[k], total) for k, i in located.items()}
    bad = any(v in ("different", "unverified") for v in ratios.values())
    extras = sum(n for k, n in counts.items() if k not in FIELDS and n is not None)
    additions = bool(complete and total and total == limited + opened and opened == local + extras)
    full = all(ratios[k] == "agrees" for k in FIELDS)
    return counts, dict(complete=complete, invalid=invalid, ratios=ratios, sums=additions,
                        other_classes=bool(extras), full=full, consistent=additions and not invalid and not bad)


def movement(table, located, first, last):
    notes = {}
    for k, n in located.items():
        lhs, rhs = first[k], last[k]
        subtotal = table[n][7]
        sign = -1 if subtotal.startswith("-") else 1
        amount = integer(subtotal[1:] if subtotal.startswith(("-", "+")) else subtotal)
        if amount is None or lhs is None or rhs is None:
            notes[k] = "absent" if subtotal in MISSING else "unknown"
        else:
            notes[k] = "agrees" if rhs - lhs == amount*sign else "different"
    return notes


def interpret(views):
    a, b = views
    left, right = headers(a), headers(b)
    if len(left) != 1 or left != right:
        return "header", None
    at, = left
    rows = identify(a, at)
    if not rows or rows != identify(b, at):
        return "row", None
    required = [at, *rows.values()]
    if any(a[i] != b[i] for i in required):
        return "disagreement", None
    prior, opening = endpoint(a, rows, "before")
    current, closing = endpoint(a, rows, "after")
    changes = movement(a, rows, prior, current)
    consistent = opening["consistent"] and closing["consistent"] and not any(
        c in {"different", "unknown"} for c in changes.values())
    info = dict(header=at, lines=rows, readings=pin([a[n] for n in required]), movement=changes,
                opening=opening, closing=closing, both_endpoints=consistent)
    return "read", (info, prior, current)


def context(data, target, n):
    year = target["period"][:4]
    term = year + ("\u5e74\u5e74\u5ea6\u62a5\u544a" if target["period"].endswith("1231") else "\u5e74\u534a\u5e74\u5ea6\u62a5\u544a")
    details = []
    for engine in ENGINES:
        pages = data["pages"][engine]
        lead = norm("".join(pages[:6]))
        page = norm(pages[n-1])
        exact = bool(re.search(r"(?<!\d)" + target["code"] + r"(?!\d)", lead))
        details.append(dict(code=exact, period=term in lead,
                            unit="\u5355\u4f4d:\u80a1" in page and not re.search(r"\u5355\u4f4d:(?:\u767e|\u5343|\u4e07|\u4ebf)\u80a1", page)))
    return {k: all(v[k] for v in details) for k in details[0]}


def tables(base, file, doc, n):
    pos = doc["pages"][str(n)]
    coords = physical(base, file, doc["source"], n, pos["controls"])
    grids = [cells(coords[engine], pos["grid"]) for engine in ENGINES]
    require([pin(v) for v in grids] == pos["tables"], "Positioned text changed")
    return grids


def view(base, p, doc, target, loc, roots, source):
    value, evidence = local(base, p, source, roots)
    require(evidence == loc["text"] and loc["clean"] and loc["title"] == pin(target) and loc["file"] == source[0]
            and pin(loc) == doc["observations"], "Unverified table date, issuer or reading")
    entry = resolve(p, roots)
    require(entry and entry[1] == doc["source"], "Changed public file")
    pages = sorted({n for left, right in loc["events"]["movement"] for n in range(left, right+1)})
    found, stages = [], {}
    for n in pages:
        stage, item = interpret(tables(base, entry[0], doc, n))
        stages[str(n)] = stage
        if item:
            found.append((n, *item))
    result = dict(code=target["code"], period=target["period"], day=target["day"], original=target["standard"],
                  attempts=stages, count=len(found))
    if len(found) == 1:
        n, table, prior, closing = found[0]
        printed = context(value, target, n)
        eligible = bool(target["standard"] and all(printed.values()) and table["both_endpoints"])
        result.update(page=n, table=table, printed=printed, evidence=eligible,
                      values=pin([p, prior, closing]))
        return result, (prior, closing)
    return result, None


def review(base):
    ledgers = assignments(base, HOST)
    locations = load(base / ROOT / "locations", LOCATION[HOST])["records"]
    docs = load(base / ROOT / "titles", PUBLICATIONS)["documents"]
    boundaries = load(base / ROOT / "borders", EVIDENCE)["records"]
    results, roots = {}, stores(base)
    for p, loc in sorted(locations.items()):
        target = docs[p]
        if target["form"] != "full" or not loc["events"]["movement"]:
            continue
        require(target["period"][4:] in ("0630", "1231"), "Unexpected quarter")
        results[p], _ = view(base, p, boundaries[p], target, loc, roots, ledgers[p])
    require(len(results) == 20 and sum(t["original"] for t in results.values()) == 18, "Different original selection")
    return dict(host=HOST, positions=EVIDENCE, publications=PUBLICATIONS, records=results, **SAFETY)


def counts(data):
    items = list(data["records"].values())
    paired = [r for r in items if r["count"] == 1]
    return dict(files=len(items), read=len(paired), attempts=Counter(tag for x in items for tag in x["attempts"].values()),
                context=Counter(k for r in paired for k, v in r["printed"].items() if v),
                both=sum(int(r["table"]["both_endpoints"]) for r in paired),
                complete=sum(int(r["evidence"]) for r in paired))


def report(base=DEFAULT.parent, *, save=False):
    data = review(base)
    require(pin(data) == CONFIRMED, "Different movement table controls")
    if save:
        persist(base / ROOT / "endpoints", data)
    return dict(proof=CONFIRMED, summary=counts(data), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
