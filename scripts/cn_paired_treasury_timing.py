"""Compare the date-specific repurchase narrative with the separate fiscal and custody columns."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re

from scripts.cn_paired_fiscal_borders import INDEX, PUBLICATIONS, reading
from scripts.cn_paired_fiscal_repurchase import (
    DEFAULT, ENGINES, FISCAL, PROOF as TREASURY, QTY, REPURCHASE, ROOT, SAFETY, evidence, load,
    norm, outlines, persist, pin, quantities, require, stores, targets, verify,
)


SELECTION = {
    "1205953433": ("20190329", [33]),
    "1206277638": ("20190517", [1, 2, 3]),
    "1206337539": ("20190606", [1, 2]),
    "1206351783": ("20190614", [3]),
    "1206375348": ("20190621", [3]),
    "1206375351": ("20190621", [1]),
    "1206727453": ("20190830", [26]),
    "1207217866": ("20200103", [1, 2]),
    "1207408953": ("20200327", [41]),
    REPURCHASE: ("20200612", [1, 2, 3]),
}
FISCALS = ("1205953433", "1206727453", "1207408953")
PROOF = "13fbf4488438d2fa97f23ceb4435fe93118cac390aa45579cf673bf460b81590"


def quantity(page, context):
    value, = quantities(re.compile(context + QTY + "\u80a1"), page)
    require(value > 0, "Invalid purchased quantity")
    return value


def disclosure(number, pages):
    page = pages[0]
    if number in FISCALS:
        require("\u80a1\u4efd\u53d8\u52a8\u60c5\u51b5\u8bf4\u660e" in page and "\u9650\u552e\u80a1\u4efd\u53d8\u52a8\u60c5\u51b5" in page and "\u9650\u552e\u539f\u56e0" in page
                and "\u516c\u53f8\u56de\u8d2d\u4e13\u7528\u8bc1\u5238\u8d26\u6237" in page.split("\u9650\u552e\u539f\u56e0", 1)[1], "Unverified restricted account heading")
    current = "\u622a\u81f32019\u5e7412\u670831\u65e5,\u516c\u53f8\u672c\u6b21\u5df2\u7d2f\u8ba1\u56de\u8d2d\u80a1\u4efd\u6570\u91cf\u4e3a"
    total = "\u622a\u6b622019\u5e7412\u670831\u65e5,\u4e09\u6b21\u56de\u8d2d\u80a1\u4efd\u7684\u6570\u91cf\u7d2f\u8ba1\u4e3a"
    if number == "1205953433":
        require("2018\u5e7412\u67085\u65e5\u5b8c\u6210" in page, "Missing completion date")
        return dict(initial=quantity(page, "\u622a\u81f32018\u5e7412\u670831\u65e5,\u516c\u53f8\u5df2\u7d2f\u8ba1\u56de\u8d2d\u80a1\u4efd\u6570\u91cf\u4e3a"))
    if number == "1206277638":
        require("\u56de\u8d2d\u4e13\u7528\u8bc1\u5238\u8d26\u6237" in pages[2], "Missing custody description")
        return dict(may=quantity(page, "2019\u5e745\u670815\u65e5,\u516c\u53f8\u5b8c\u6210\u4e86\u80a1\u4efd\u56de\u8d2d\u3002\u672c\u6b21\u56de\u8d2d\u516c\u53f8\u80a1\u4efd\u5408\u8ba1"),
                    initial=quantity(pages[1], "\u622a\u81f32018\u5e7412\u67085\u65e5,\u516c\u53f8\u5df2\u7d2f\u8ba1\u56de\u8d2d\u80a1\u4efd\u6570\u91cf\u4e3a"),
                    first_two=quantity(pages[1], "\u622a\u6b622019\u5e745\u670815\u65e5,\u4e24\u6b21\u56de\u8d2d\u80a1\u4efd\u7684\u6570\u91cf\u7d2f\u8ba1\u4e3a"))
    if number == "1206337539":
        issued, excluded, paid = quantities(re.compile(
            "\u516c\u53f8\u4ee52018\u5e74\u672b\u603b\u80a1\u672c" + QTY + "\u80a1\u6263\u51cf\u4e0d\u53c2\u4e0e\u5229\u6da6\u5206\u914d\u7684\u56de\u8d2d\u80a1\u4efd" + QTY + "\u80a1,\u5373" + QTY + "\u80a1\u4e3a\u57fa\u6570"), page)
        require("\u56de\u8d2d\u4e13\u7528\u8bc1\u5238\u8d26\u6237" in pages[1] and excluded + paid == issued, "Unverified dividend arithmetic")
        return dict(total=issued, excluded=excluded, paid=paid)
    if number in ("1206351783", "1206375348"):
        require("2019\u5e745\u670817\u65e5" in page and "\u524d\u4e24\u6b21\u56de\u8d2d\u80a1\u4efd" in page, "Missing earlier completion")
        return dict(first_two=quantity(page, "\u622a\u81f32019\u5e745\u670815\u65e5,\u516c\u53f8\u5df2\u7d2f\u8ba1\u56de\u8d2d\u80a1\u4efd\u6570\u91cf\u4e3a"))
    if number == "1206375351":
        require("\u76ee\u524d\u5168\u90e8\u5b58\u653e\u4e8e\u516c\u53f8\u56de\u8d2d\u4e13\u7528\u8bc1\u5238\u8d26\u6237" in page, "Missing custody notice")
        return dict(may=quantity(page, "2019\u5e745\u670815\u65e5\u5b9e\u65bd\u5b8c\u6bd5,\u672c\u6b21\u56de\u8d2d\u516c\u53f8\u80a1\u4efd\u5408\u8ba1"))
    if number == "1206727453":
        return dict(may=quantity(page, "2019\u5e745\u670815\u65e5\u5b8c\u6210.{1,6}\u56de\u8d2d\u80a1\u4efd.{1,4},\u672c\u6b21\u56de\u8d2d\u516c\u53f8\u80a1\u4efd\u5408\u8ba1"),
                    change=quantity(page, "\u62a5\u544a\u671f\u5185,\u516c\u53f8\u7d2f\u8ba1\u56de\u8d2d\u80a1\u4efd"),
                    first_two=quantity(page, "\u622a\u6b622019\u5e746\u670830\u65e5,\u516c\u53f8\u7d2f\u8ba1\u56de\u8d2d\u80a1\u4efd"),
                    later=quantity(page, "\u622a\u6b62.{1,3}\u62ab\u9732\u65e5,\u516c\u53f8\u7d2f\u8ba1\u56de\u8d2d\u80a1\u4efd"))
    if number == "1207217866":
        return dict(in_year=quantity(page, current), year=quantity(pages[1], total),
                    first_two=quantity(pages[1], "\u622a\u81f32019\u5e745\u670815\u65e5,\u516c\u53f8\u524d\u4e24\u6b21\u5df2\u56de\u8d2d\u80a1\u4efd\u6570\u91cf\u4e3a"))
    require(number == "1207408953", "Unexpected repurchase report")
    return dict(may=quantity(page, "2019\u5e745\u670815\u65e5\u5b8c\u6210.{1,6}\u56de\u8d2d\u80a1\u4efd.{1,4},\u56de\u8d2d\u80a1\u4efd\u6570\u91cf"),
                in_year=quantity(page, current.replace("\u516c\u53f8\u672c\u6b21", "\u672c\u6b21")), year=quantity(page, total),
                later_round=quantity(page, "\u622a\u6b62.{1,3}\u62ab\u9732\u65e5,\u672c\u6b21\u5df2\u7d2f\u8ba1\u56de\u8d2d\u80a1\u4efd\u6570\u91cf\u4e3a"),
                later=quantity(page, "\u622a\u6b62.{1,3}\u62ab\u9732\u65e5,\u4e09\u6b21\u56de\u8d2d\u80a1\u4efd\u7684\u6570\u91cf\u7d2f\u8ba1\u4e3a"))


def phrases(base, published, records):
    roots = stores(base)
    amounts, facts = {}, {}
    for path, info in published.items():
        number = Path(path).stem
        if number not in SELECTION or number == REPURCHASE:
            continue
        day, page_numbers = SELECTION[number]
        require(number not in facts and info["code"] == "601126" and info["day"] == day
                and path[10:20].replace("-", "") == day, "Changed issuer or date")
        _, data = reading(base, (path, info, records[path]), roots)
        pages = [data["pages"][k] for k in ENGINES]
        require(len(pages[0]) == len(pages[1]) >= max(page_numbers) and not any(data["issues"].values())
                and all(re.search(r"(?<![0-9])601126(?![0-9])", norm("".join(v[:6]))) for v in pages),
                "Incomplete repurchase file or code")
        first, second = [[norm(v[i-1]) for i in page_numbers] for v in pages]
        require(first == second and all(first), "Different native selected pages")
        amounts[number] = disclosure(number, first)
        facts[number] = dict(disclosed=day, pages=page_numbers, readings=pin(first), source=records[path]["source"],
                             fields=sorted(amounts[number]))
    require(len(facts) == len(SELECTION)-1, "Missing narrative")
    return amounts, facts


def compare(amounts, fiscal, before, after):
    first, middle, last = (amounts[n] for n in FISCALS)
    release, allocation, proposal, report, amendment, update = (
        amounts[n] for n in ("1206277638", "1206337539", "1206351783", "1206375348", "1206375351", "1207217866"))
    initial, may, two = first["initial"], release["may"], release["first_two"]
    partial, year = last["in_year"], last["year"]
    a, b, c = (fiscal[n] for n in FISCALS)
    return dict(initial=initial == release["initial"] == a[1]["limited"] == b[0]["limited"] == c[0]["limited"],
                may=may == middle["may"] == middle["change"] == amendment["may"] == last["may"],
                first_two=initial+may == two == proposal["first_two"] == report["first_two"] ==
                middle["first_two"] == update["first_two"] == before["account"] == b[1]["limited"],
                excluded=allocation["excluded"] == two, paid=allocation["paid"] == b[1]["open"],
                issued=all(row["issued"] == allocation["total"] for pair in (a, b, c, [before, after]) for row in pair),
                round=partial == update["in_year"], year=two+partial == year == update["year"] == c[1]["limited"],
                half_later=two < middle["later"] <= year, later=two+last["later_round"] == last["later"],
                increment=year < last["later"] <= after["account"], different=year != after["account"],
                unrestricted=before["limited"] == after["limited"] == 0)


def inspect(base):
    docs = load(base / ROOT / "titles", PUBLICATIONS)["documents"]
    index = load(base / ROOT / "readings-index", INDEX["complete"])["records"]
    fiscal, amounts = verify(base)
    old = load(base / ROOT / "treasury", TREASURY)
    require(pin(fiscal) == FISCAL and all(fiscal["records"][n]["complete"] for n in FISCALS)
            and old["issuer"] == "601126" and old["disclosed"] == SELECTION[REPURCHASE][0], "Different filings")
    observed, facts = phrases(base, docs, index)
    _, views, data = outlines(base, REPURCHASE, targets(base)[REPURCHASE], stores(base))
    before, after = evidence(data, views)
    return dict(host="quantitative", inputs=[PUBLICATIONS, INDEX["complete"], FISCAL, TREASURY],
                records=facts, checks=compare(observed, amounts, before, after), **SAFETY)


def report(base=DEFAULT.parent, *, save=False):
    data = inspect(base)
    require(pin(data) == PROOF, "Changed narrative or custody evidence")
    if save:
        persist(base / ROOT / "custody", data)
    return dict(proof=PROOF, checks=data["checks"], **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
