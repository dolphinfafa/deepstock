"""Check the corroboration of each historical C1 amount at the supplier, earliest and latest visible dates."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

from scripts.report_cn_comparative_grid import DOCUMENT, FILE, measure
from scripts.report_cn_later_releases import BASELINE, READINGS, VERSIONS
from scripts.report_cn_original_supplement import UNREAD, certify
from scripts.report_cn_other_controls import DEFAULT, DIGEST, FOLDER, GROUPS, SAFETY, load, persist, pin, require


REVISIONS = "a03a95336c7b884adfb356c04784f3f62a56aec478ce54bd92cfa3ccbeee0fc2"
GRID = "0a1a9b02cc2d8bd4288b8c481e0c7c7d6622d7b8dbc4ebd8b9e1a7ae3cd5d642"
SUPPORT = {
    "server": "4301a942a4ecff0d76d22c0bccca7ae2671907294de1a6eb87577cfca847758e",
    "quantitative": "689478439cde9851b96f798f0c87abdd3b23e77ad463fc5f96b4d311eb88d3d8",
}


def additions(folder, documents):
    verified = {}
    for host, proof in SUPPORT.items():
        data = load(folder / "additional", proof)
        original = load(folder / "readings", READINGS[host])["results"]
        require(data["host"] == host and data["basis"] == UNREAD[host] and data["inputs"] == READINGS[host]
                and data["readers"] == VERSIONS and not verified.keys() & data["records"].keys(), "Foreign evidence")
        required = {k for k, v in original.items() if not v["native"] and v["table"]["status"] == "none"}
        require(required == data["records"].keys(), "Changed unanswered reports")
        for path, row in data["records"].items():
            doc = documents[path]
            require([row["code"], row["end"], row["day"]] == [doc["issuer"], doc["period"], doc["day"]]
                    and doc["proof"] == row["receipt"] == pin(original[path])
                    and row["source"] == original[path]["source"] and not doc["current"]
                    and bool(row["printed"]) == bool(row["step"])
                    and (not row["printed"] or DIGEST.fullmatch(row["printed"])), "Changed report identity")
            if row["summary"]:
                step, value, pages = certify(row["views"], {})
                require([step, value, pages] == [row["step"], row["printed"], row["summary"]],
                        "Different summary witness")
            verified[path] = row
    require(verified.keys() == {k for k, v in documents.items() if not v["current"]}, "Changed baseline coverage")
    return verified


def combine(path, doc, new, prior, grid):
    """A coarser printed figure never corroborates the supplier's final digits."""
    routes = {}
    if doc["current"]:
        routes["original"] = doc["current"]
    if prior and prior["amount"]:
        routes["earlier"] = prior["amount"]
    if new and new["step"] == 1:
        routes["supplement"] = new["printed"]
    if "dispute" in doc["flags"]:
        require(path == DOCUMENT and new["source"] == FILE and grid["issuer"][0] == new["printed"]
                and grid["issuer"][0] not in grid["company"] and grid["original_conflict_retained"],
                "Unresolved ownership dispute")
        routes["grid"] = grid["issuer"][0]
    require(len(set(routes.values())) <= 1, "Different exact amounts")
    coarse = bool(new and new["step"] and new["step"] > 1)
    return dict(current=next(iter(routes.values()), None), routes=sorted(routes), source=doc["proof"],
                displayed=new["printed"] if coarse else None, step=new["step"] if coarse else None,
                warnings=doc["flags"], title=doc["title"], day=doc["day"], identity=doc["identity"])


def result(paths, value, docs):
    if not paths:
        return "absent"
    states = set()
    for path in paths:
        item = docs[path]
        if item["current"]:
            states.add("same" if item["current"] == value else "different")
        elif item["displayed"]:
            states.add("display_equal" if item["displayed"] == value else "display_other")
        else:
            states.add("unknown")
    status = next(iter(states)) if len(states) == 1 else "mixed"
    if len({docs[p]["current"] for p in paths if docs[p]["current"]}) > 1:
        status = "conflict"
    return ("tie_" if len(paths) > 1 else "") + status


def field(t, cutoff, docs):
    series, days, token = t["series"], t["days"], t["amount"]
    require(days == sorted(days) == [docs[k]["day"] for k in series] and len(set(series)) == len(series)
            and all(t["period"] < d < cutoff for d in days) and t["period"] < t["publication"] < cutoff,
            "Publication after cutoff or inconsistent version series")
    exact = [k for k in series if docs[k]["day"] == t["publication"]]
    require(exact == t["exact"], "Different exact positions")
    first = [k for k in series if docs[k]["day"] == days[0]]
    last = [k for k in series if docs[k]["day"] == days[-1]]
    a, b, z = (result(paths, token, docs) for paths in (exact, first, last))
    if t["match"] in ("same", "different", "tie_same"):
        require(t["match"] == a, "Contradicted earlier testimony")
    values = {docs[k]["current"] for k in series if docs[k]["current"]}
    return dict(key=[t["issuer"], t["period"], t["publication"]], added=t["added"], original=t["match"],
                match=a, first=b, last=z, supplemental=t["supplemental"], first_paths=first, last_paths=last,
                exact=exact, after=bool(t["after"]), before=bool(t["before"]), different=bool(values - {token}),
                changed=len(values) > 1, all_versions=bool(series) and all(docs[k]["current"] == token for k in series),
                marked=any(docs[k]["title"] != "unmarked" for k in exact),
                direct=bool(exact) and all(docs[k]["identity"] == "direct" for k in exact))


def by_term(terms):
    unique = {}
    for t in terms:
        old = unique.setdefault(tuple(t["key"]), t)
        require(all(t[k] == old[k] for k in ("added", "original", "match", "exact", "supplemental")),
                "Inconsistent reading by publication")
    return dict(keys=Counter(t["match"] for t in unique.values()), uses=Counter(t["match"] for t in terms),
                first=Counter(t["first"] for t in terms), last=Counter(t["last"] for t in terms),
                difference=sum(t["different"] for t in terms), changed=sum(t["changed"] for t in terms),
                later_difference=sum(t["last"] == "different" and t["after"] for t in terms))


def aggregate(records, group):
    chosen = [v for v in records if group == "all" or group == v["category"] or group == "normal" and v["normal"]]
    fields = [t for r in chosen for t in r["terms"].values()]
    totals, outstanding = Counter(), Counter()
    for r in chosen:
        seq = list(r["terms"].values())
        require(len(seq) == 3, "Incomplete role set")
        same = all(t["match"] == "same" for t in seq)
        ties = all(t["match"] in ("same", "tie_same") for t in seq)
        broader = all(t["match"] in ("same", "tie_same") or t["supplemental"] in ("same", "annual_sum") for t in seq)
        totals["original"] += all(t["original"] == "same" for t in seq)
        totals["same"] += same
        totals["direct"] += same and all(t["direct"] for t in seq)
        totals["marked"] += same and any(t["marked"] for t in seq)
        totals["with_ties"] += ties
        totals["with_evidence"] += broader
        totals["first"] += all(t["first"] == "same" for t in seq)
        totals["last"] += all(t["last"] == "same" for t in seq)
        totals["all_versions"] += all(t["all_versions"] for t in seq)
        totals["changed"] += any(t["changed"] for t in seq)
        totals["difference"] += any(t["different"] for t in seq)
        totals["later_change"] += same and any(t["after"] and t["last"] == "different" for t in seq)
        totals["unknown_last"] += same and any("same" not in t["last"] and t["last"] != "different" for t in seq)
        if not broader:
            issues = {t["match"] if t["match"] != "absent" else t["supplemental"] for t in seq
                      if t["match"] not in ("same", "tie_same") and t["supplemental"] not in ("same", "annual_sum")}
            outstanding["+".join(sorted(issues))] += 1
    return dict(months=len(chosen), totals=totals, outstanding=outstanding, fields=by_term(fields))


def report(base=DEFAULT, *, save=False):
    folder = base / FOLDER
    baseline, revision = load(folder / "comparison", BASELINE), load(folder / "revisions", REVISIONS)
    readings = baseline["documents"]
    supp = additions(folder, readings)
    grid = measure(base)
    require(pin(grid) == GRID and revision["sources"][2] == BASELINE, "Different ownership evidence")
    docs = {k: combine(k, x, supp.get(k), revision["prior"].get(k), grid) for k, x in readings.items()}
    require(all(docs[k]["current"] == v["current"] for k, v in revision["reports"].items()),
            "Different later value")
    records = [dict(code=r["code"], cutoff=r["cutoff"], normal=r["normal"], category=r["category"], proof=pin(r),
                    terms={role: field(t, r["cutoff"], docs) for role, t in r["terms"].items()})
               for r in baseline["records"]]
    terms = [t for r in records for t in r["terms"].values()]
    summary = {g: aggregate(records, g) for g in GROUPS}
    summary.update(added=by_term([t for t in terms if t["added"]]), retained=by_term([t for t in terms if not t["added"]]),
                   routes=Counter("+".join(v["routes"]) if v["routes"] else "display" if v["displayed"] else "unknown"
                                  for v in docs.values()))
    output = dict(sources=[BASELINE, REVISIONS, GRID, SUPPORT], documents=docs, records=records, summary=summary, **SAFETY)
    if save:
        persist(folder / "corroboration", output)
    return dict(proof=pin(output), all=summary["all"], normal=summary["normal"], routes=summary["routes"], **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
