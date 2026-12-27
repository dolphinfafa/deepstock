"""Reconcile all 39 residual months after exact-cent C1 document checks, preserving the original cutoffs."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path

from scripts.report_cn_corrected_signs import BASELINE, CONFIRMED, CORROBORATION, FOLDER, ROOT
from scripts.report_cn_original_scans import SUBDIR
from scripts.report_cn_original_witnesses import DEFAULT, SAFETY, SUPPORT, load, persist, pin, require
from scripts.report_cn_other_controls import READINGS, source
from scripts.report_cn_other_sources import FOLDER as INPUTS, HISTORY

CHANGES = "dbcbd2f7ade469882c1f4acb550d0844c91606cc6d11eb428e8cffcbbafe6061"
SCANS = "08b5321c0aea2945d9362645faa131c327c549c43c4d30281c098aaa13411305"
TABLES = {
    "server": "3f3fe0ed17280ecc3a925dc766b94df04f14b88537ba30a56b75bd1440a78afd",
    "quantitative": "3cbd4d54d54d230c8abacebd9553d2f9d52c0992d8621d5ae4974e12ca64238d",
}
COVERS = {
    "server": "cccc58c9de8b3ad3737a83db342c5c2edb3cf6dfb510066942897a4e2ad1b769",
    "quantitative": "59b2ea496dafdf84db36af98f85882638929c8caa193f022ce3356f85b1f3fd9",
}
CHINA = timezone(timedelta(hours=8))


def evidence(folder, documents):
    covers, tables = {}, {}
    for host in TABLES:
        old = load(folder / "additional", SUPPORT[host])["records"]
        current = load(folder / "displays", TABLES[host])
        dates = load(folder / "covers", COVERS[host])
        require(dates["host"] == current["host"] == host and dates["input"] == READINGS[host]
                and current["source"] == SUPPORT[host] and not tables.keys() & current["records"].keys()
                and not covers.keys() & dates["records"].keys(), "Unexpected host or duplicate")
        for k, table in current["records"].items():
            require(table["receipt"] == pin(old[k]) and table["unit"] == old[k]["step"]
                    and table["summary"] == old[k]["printed"] and documents[k]["proof"] == old[k]["receipt"]
                    and table["step"] > 1, "Changed display or date")
            tables[k] = table
        for k, cover in dates["records"].items():
            require(cover["receipt"] == documents[k]["proof"] and cover["day"] is None,
                    "Cover cannot settle a day")
            covers[k] = cover
    return covers, tables


def trace(path, control, issuer):
    row, status = control["entries"][path]
    code, k, _, ms, size, _ = row
    moment = datetime.fromtimestamp(ms // 1000, CHINA) + timedelta(milliseconds=ms % 1000)
    day = moment.strftime("%Y%m%d")
    require(k == path and code == issuer and path[10:20].replace("-", "") == day and size > 0, "Wrong publication date")
    return dict(path=path, date=day, timestamp=moment.isoformat(), proof=pin([row, status]))


def earlier(t, covers, docs, control, cutoff):
    require(not t["exact"] and not t["evidence"] and 1 <= len(t["series"]) <= 2 and t["before"] == 1,
            "Missing or tied earlier date")
    paths = t["series"]
    timing = [trace(k, control, t["issuer"]) for k in paths]
    when = datetime.strptime(t["publication"], "%Y%m%d")
    prior = (when - timedelta(days=1)).strftime("%Y%m%d")
    require(timing[0]["date"] == prior and prior < t["publication"] < cutoff and
            all(t["publication"] < item["date"] < cutoff for item in timing[1:]), "Different source day or leakage")
    require(all(docs[k]["current"] == t["amount"] and covers[k]["day"] is None for k in paths),
            "Different amount or claimed cover date")
    return dict(timing=timing, covers=[covers[k] for k in paths], supplied=t["publication"],
                before=True, same_day=False, later=len(paths)-1)


def examine(t, x, row, data):
    docs, control, leads, tables, covers, scans, changes = data
    if x["match"] in ("same", "tie_same") or x["supplemental"] in ("same", "annual_sum"):
        return None
    switch = x["match"]
    token = t["amount"]
    item = dict(issuer=t["issuer"], period=t["period"], stamp=t["publication"], source=pin(t))
    if switch.startswith("display_"):
        k, = t["exact"]
        table = tables[k]
        require(docs[k]["displayed"] == table["summary"] and table["shown"] == token
                and table["day"] == t["publication"] and table["period"] == t["period"]
                and (table["summary"] == token) == (switch == "display_equal"), "Amount differs at statement precision")
        item.update(group="coarse_statement", path=k, step=table["step"], summary_step=table["unit"],
                    summary_equal=table["summary"] == token, statement_equal=True, exact_cents=False)
    elif switch == "absent" and t["supplemental"] == "rounded_only":
        require(t["issuer"] == "002715" and t["period"] == "20130930" and len(t["evidence"]) == 2,
                "Different listing witness")
        for path, status in t["evidence"]:
            v = leads[path]["terms"][t["period"]]
            require(status == "display_equal" and v["display"] == token and v["step_fen"] == 10000,
                    "Different rounded prospectus")
        item.update(group="coarse_listing", step=10000, statement_equal=False, exact_cents=False)
    elif switch == "absent" and t["supplemental"] == "unresolved":
        detail = earlier(t, covers, docs, control, row["cutoff"])
        item.update(group="earlier_day", chronology=detail)
    elif switch == "unknown":
        k, = t["exact"]
        require(k in scans and not scans[k]["native"] and not scans[k]["substitute"], "Unverified scan")
        item.update(group="ocr_only", path=k, proof=pin(scans[k]))
    else:
        require(switch == "different" and row["code"] == "000030.SZ" and x["last"] == "same"
                and (row["code"], row["cutoff"]) in changes, "Unaccounted difference")
        item.update(group="later_only", original_mismatch=True)
    return item


def report(base=DEFAULT, *, save=False):
    folder = base / FOLDER
    exact = load(folder / "comparison", BASELINE)
    full = load(folder / "corroboration", CORROBORATION)
    control = load(base / ROOT / "confirmed", CONFIRMED)
    chronology = load(base / INPUTS / "history", HISTORY)
    _, leads = source(base, control)
    covers, tables = evidence(folder, exact["documents"])
    scans = load(base / SUBDIR / "ocr", SCANS)["reports"]
    changes = {(v["code"], v["cutoff"]) for v in load(folder / "signed_changes", CHANGES)["records"]
               if v["change"] == "later_matches"}
    data = full["documents"], control, leads, tables, covers, scans, changes
    remaining, fields = [], []
    for row, x, old in zip(exact["records"], full["records"], chronology["records"], strict=True):
        require(x["proof"] == pin(row) and (row["code"], row["cutoff"]) == (old["code"], old["cutoff"]),
                "Different month ordering")
        outstanding = {}
        for role, t in row["terms"].items():
            v = examine(t, x["terms"][role], row, data)
            if v:
                traces = old["terms"][role]["histories"]["joined"]
                require(traces[-1][:2] == [t["publication"], t["amount"]]
                        and t["publication"] < row["cutoff"], "Different dated history")
                v["history"] = pin(traces)
                outstanding[role] = v
        if outstanding:
            kinds = {v["group"] for v in outstanding.values()}
            require(len(kinds) == 1, "Different issues within month")
            remaining.append(dict(code=row["code"], cutoff=row["cutoff"], normal=row["normal"],
                                  cause=next(iter(kinds)), terms=outstanding))
            fields.extend(outstanding.values())
    require(len(remaining) + full["summary"]["all"]["totals"]["with_evidence"] == len(exact["records"])
            and {v["path"] for v in fields if v["group"] == "coarse_statement"} == tables.keys()
            and {n["path"] for v in fields if v["group"] == "earlier_day" for n in v["chronology"]["timing"]}
                == covers.keys() and {v["path"] for v in fields if v["group"] == "ocr_only"} == scans.keys(),
            "Missing unresolved case or publication")
    result = dict(months=Counter(r["cause"] for r in remaining),
                  normal=Counter(r["cause"] for r in remaining if r["normal"]),
                  uses=Counter(v["group"] for v in fields), keys=len({(v["issuer"], v["period"], v["stamp"]) for v in fields}),
                  summary_only_difference=sum(v.get("summary_equal") is False for v in fields))
    output = dict(sources=[BASELINE, CORROBORATION, HISTORY, CONFIRMED, CHANGES, SCANS, TABLES, COVERS],
                  records=remaining, summary=result, **SAFETY)
    if save:
        persist(base / SUBDIR / "unresolved", output)
    return dict(proof=pin(output), **result, **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
