"""Verify dated issuer share classifications for the three repeated daily activity cases."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import date
import gzip
import json
from pathlib import Path

from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_listing_notices import receipt, valid
from scripts.cn_band_announcements import historical
from scripts.cn_listing_directory import window
from scripts.cn_prior_text import cached
from scripts.report_cn_interim_comparisons import norm
from scripts.report_cn_turnover_controls import (
    AREA, DEFAULT, REGISTER as PAIRS, REPEAT, calendar_slots, pin, pinned_sessions, require,
)
from scripts.report_cn_turnover_windows import compare, units

REGISTER = "d57c10c0e8bafe6e82c1275ca19f3788388daed36661ef8bc678168b95f5a312"
WINDOWS = {
    "000901": (("20090910", "20090925"), ("20091201", "20100430")),
    "002563": (("20140220", "20140430"), ("20140801", "20140831"), ("20150215", "20150325")),
    "002862": (("20200401", "20200531"), ("20200601", "20200831")),
}
FILES = {
    "57071157", "57730764", "57890790", "57808500", "63650795", "63763175", "63850640", "63827263",
    "1200172906", "1200706614", "1200687041", "1207461689", "1207461688", "1207851921", "1207681256",
    "1207954967", "1208002226", "1208196082", "1208196090", "1208207324", "1208207323", "1208233889", "1208278421",
}
REVIEW = {
    "57071157": (21, "\u516c\u53f8\u76ee\u524d\u80a1\u672c\u7ed3\u6784", "\u65e0\u9650\u552e\u6761\u4ef6\u7684\u6d41\u901a\u80a1\u5408\u8ba1221,759,998", "\u80a1\u4efd\u603b\u6570221,759,998"),
    "57730764": (7, "\u622a\u6b622009\u5e7412\u670831\u65e5", "\u65e0\u9650\u552e\u6761\u4ef6\u80a1\u4efd195,567,557", "26,192,441221,759,998", "\u80a1\u4efd\u603b\u6570221,759,998"),
    "63650795": (1, "60,000\u4e07\u80a1", "\u4e0a\u5e02\u6d41\u901a\u65e5\u671f\u4e3a2014\u5e743\u670812\u65e5"),
    "63763175": (2, "\u80a1\u4efd\u9501\u5b9a\u671f\u9650\u5ef6\u957f\u81f32015\u5e743\u670811\u65e5"),
    "63850640": (1, "\u529e\u7406\u5b8c\u6bd5\u8ffd\u52a0\u9650\u552e", "600,000,00089.55", "\u65e0\u9650\u552e\u6d41\u901a\u80a1596,492,02289.0370,000,00010.45",
                 "\u603b\u80a1\u672c670,000,000100670,000,000100"),
    "1200172906": (28, "\u65e0\u9650\u552e\u6761\u4ef6\u80a1\u4efd596,492,022", "-526,492,02270,000,000", "\u80a1\u4efd\u603b\u6570670,000,000"),
    "1200706614": (44, "\u65e0\u9650\u552e\u6761\u4ef6\u80a1\u4efd70,000,00010.45%70,000,000", "\u80a1\u4efd\u603b\u6570670,000,000"),
    "1200687041": (1, "60,000\u4e07\u80a1", "\u4e0a\u5e02\u6d41\u901a\u65e5\u671f\u4e3a2015\u5e743\u670812\u65e5"),
    "1207461689": (1, "48,840,000\u80a1", "4,500,000\u80a1", "44,340,000\u80a1", "\u4e0a\u5e02\u6d41\u901a\u65e5\u4e3a2020\u5e744\u670813\u65e5"),
    "1207851921": (2, "\u8d77\u59cb\u4ea4\u6613\u65e5\u4e3a2020\u5e745\u670829\u65e5", "\u9ad8\u7ba1\u9501\u5b9a\u80a132,609,700", "48,914,55040.76", "6,750,0005.62",
                   "\u65e0\u9650\u552e\u6761\u4ef6\u6d41\u901a\u80a142,890,30053.6121,445,15064,335,450", "120,000,000100.00"),
    "1208196082": (35, "\u6709\u9650\u552e\u6761\u4ef6\u80a1\u4efd4,500,000", "6,750,0005.62%", "\u65e0\u9650\u552e\u6761\u4ef6\u80a1\u4efd75,500,000",
                   "113,250,00094.38%", "\u80a1\u4efd\u603b\u657080,000,000", "120,000,000100.00%"),
    "1208196090": (1, "2020\u5e748\u670818\u65e5", "6,000,000\u80a1", "\u672c\u6b21\u80a1\u4efd\u8f6c\u8ba9\u5c1a\u9700\u53cc\u65b9"),
    "1208233889": (1, "\u6743\u76ca\u53d8\u52a8\u62a5\u544a\u4e66(\u4e00)", "\u8d28\u62bc\u516c\u53f832,399,997\u80a1"),
}
EXTRAS = {"002563.SZ": ["20140311", "20140312", "20140401", "20140417", "20150313", "20150316"],
          "002862.SZ": ["20200529", "20200601", "20200630", "20200818", "20200819", "20200831", "20200901"]}


def sources(base, refresh=False):
    area = base / AREA
    mapping, old = historical(base, set(WINDOWS))
    require(pin(old) == "03395a977d5086c17c9ffc9c659562b16d1223b73c193cc250836f95e0758230"
            and pin({k: sorted(v) for k, v in mapping.items()}) ==
            "2e82dcf7a3927c7a545eead55c3e6153b0c4285a9e14398fea0636b789cdd5b7", "Different historical issuer")
    records, history = {}, {}
    for code, intervals in WINDOWS.items():
        org, = mapping[code]
        for first, last in intervals:
            rows, refs, _ = window(area, code, org, first, last, None)
            records[code + "_" + first] = rows
            history.update(refs)
    selected = {r[1]: [r[0], r[6], r[4]] for rows in records.values() for r in rows
                if Path(r[1]).stem in FILES and r[7] == "dated"}
    require(pin(records) == "99c9d8d85343cedc0c85b16889a3d5f0cbe6140f41f48ff450271409d786e7d5"
            and pin(history) == "da6591e30c4f2e428f7867455f09e5a30e303f8a1709451a1a794a95e8f2475a"
            and pin(selected) == "85610667c97a13a533d5c0012e22fac01cc032b853c372f586a305863c4927c8",
            "Changed announcement selection")
    proofs, keys, notices = {}, {}, {}
    for name, fields in sorted(selected.items()):
        key = valid(name, fields, "pdf")
        path, proofs[name] = receipt(area, name, fields, "pdf")
        data, keys[name] = cached(path, proofs[name][0], area / "readings", refresh=refresh)
        a, b = [data["pages"][lib] for lib in ("pdfium", "pypdf")]
        require(not any(data["issues"].values()) and len(a) == len(b), "Unverified PDF reading")
        if key in REVIEW:
            number, *anchors = REVIEW[key]
            page = norm(a[number - 1])
            require(page == norm(b[number - 1]) and all(x in page for x in anchors), "Changed dated table or notice")
            notices[key] = dict(code=fields[0], published=fields[1], page=number, text=pin(page))
    require(pin(proofs) == "26a6ca54f7cabcefed91067eaeeb0e29f05445e8fef866aba92a82efebbcde01"
            and pin(keys) == "5a5110c5e20c9cd1bcabf52069dea038e0f291250f6361b79c6f250d5fb55c37"
            and notices.keys() == REVIEW.keys(), "Different supporting documents")
    return dict(issuer=pin(old), history=history, documents=proofs, native=keys, notices=notices)


def classification(code, day, issued):
    """Describe original versions only. A later publication never supplies the earlier comparison."""
    required = {"000901.SZ": "57071157", "002563.SZ": "63850640", "002862.SZ": "1207851921"}[code]
    entry = issued[required]
    require(entry["code"] == code[:6] and date.fromisoformat(day).strftime("%Y%m%d") == day,
            "Wrong issuer or date")
    if day <= entry["published"]:
        return "not_yet_public"
    if code == "000901.SZ":
        return "historical_share_table"
    if code == "002563.SZ":
        require(issued["1200687041"]["published"] == "20150311", "Changed release date")
        return "past_release" if day >= "20150312" else "registered_restriction"
    if day < "20200529":
        return "before_distribution"
    if day <= issued["1208196082"]["published"]:
        return "distribution_only"
    return "two_classifications"


def measure(base, refresh=False):
    docs = sources(base, refresh)
    root = base / AREA
    data = json.loads(gzip.decompress((root / "pairs" / (PAIRS + ".json.gz")).read_bytes()))
    require(pin(data) == PAIRS and data["holdout_locked"] and not data["strategy_input_approved"], "Changed daily pairs")
    records = [r for r in data["records"] if r["code"] in REPEAT and r["group"] == "case"]
    require(Counter(r["code"] for r in records) == {"000901.SZ": 57, "002563.SZ": 219, "002862.SZ": 38},
            "Different recurring cases")
    _, days, _, read = pinned_sessions(base / DEFAULT.name)
    cuts = {days[i] for i, slot in calendar_slots(days).items() if slot == "month_end"}
    dates, neighbors = [], {}
    for code in sorted(REPEAT):
        affected = [r["day"] for r in records if r["code"] == code]
        require(affected == sorted(set(affected)), "Unordered daily exceptions")
        start, stop = days.index(affected[0]), days.index(affected[-1])
        extras = {days[i] for i in (start - 1, start, stop, stop + 1) if 0 <= i < len(days)}
        inspect = sorted(extras | set(EXTRAS.get(code, [])))
        neighbors[code] = {}
        for day in inspect:
            bar, item = [next(r for r in read(day, k) if r["ts_code"] == code) for k in ("daily", "daily_basic")]
            neighbors[code][day] = [units(item["float_share"], 10000), units(item["total_share"], 10000),
                                     compare(bar, item)]
        for d in affected:
            dates.append([d, code, d in cuts, classification(code, d, docs["notices"])])
    return dict(source=PAIRS, disclosures=docs, dates=dates, checks=neighbors, input_changes=0,
                strategy_input_approved=False, holdout_locked=True, outcomes_examined=False)


def report(base, save=False, refresh=False):
    packet = measure(base, refresh)
    require(pin(packet) == REGISTER, "Different issuer chronology")
    if save:
        persist(base / AREA / "notices", packet)
    dates = packet["dates"]
    return dict(proof=REGISTER, counts=Counter(r[-1] for r in dates), monthly=Counter(r[-1] for r in dates if r[2]),
                input_changes=0, strategy_input_approved=False, holdout_locked=True, outcomes_examined=False)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    cli.add_argument("--refresh", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
