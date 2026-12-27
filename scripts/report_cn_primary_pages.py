"""Reopen the remaining primary summary pages, preserve every earlier publication and accounting dispute."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import shutil

from deepstock.research.portfolio.adapters.cn import exchange_symbol
from scripts.cn_advanced_layout import evidence
from scripts.cn_prior_annual_fields import document as annual
from scripts.cn_prior_fields import document as interim
from scripts.cn_prior_text import cached
from scripts.cn_public_reports import resolve
from scripts.report_cn_component_coverage import registered
from scripts.report_cn_issue_versions import (
    AREA, DEFAULT, DIGEST, READING, SAFETY, VERSIONS_PROOF, assessment, load, persist, pin, require, statistics,
)
from scripts.report_cn_original_supplement import certify, summaries
from scripts.report_cn_sign_readings import stores

PAGES = "06d81c49f8da363cdca1c279ec4d9c4169d2b2ce93d523260107f5737e42da9d"
SCOPES = ["9453ad4120316afd1d4df986908fff8a2e5987f47c42fcc43cc409c2faf2e8ed",
          "86f5c027ea621feced5abe40b6a78fddb53e858e365fe3cb42ea63544e893ec9",
          "7ffd87caa6faaa2f1eec910d4983ca03046f8bffdcb39bca68150fda4dcfd1ed"]
RESERVE = 12 * 2**30 + 220 * 2**20


def focus(source, earlier):
    docs = source["docs"]

    def spec(row):
        return [row[k] for k in ("code", "period", "day", "source")]

    missing = {p: spec(v) for p, v in docs.items() if not v["value"]}
    balances = {p: spec(docs[p]) for p, v in source["annual"].items() if v["compared"] and not v["balanced"]}
    versions = {p: spec(docs[p]) for row in earlier["records"] for t in row["fields"].values()
                if t["changed"] or t["previous_dispute"] for v in t["paths"].values() for p in v}
    parts = [missing, balances, versions]
    require([len(k) for k in parts] == [66, 5, 5] and len(missing | balances | versions) == 76
            and [pin(k) for k in parts] == SCOPES and earlier["source"] == READING, "Changed primary documents")
    return parts


def check_previous(path, entry, earlier):
    if not earlier:
        return None
    code, period, stamp, sha = entry
    require(earlier["source"].endswith("/" + path) and earlier["document_sha256"] == sha
            and earlier["period"] == period and earlier["publication"] == stamp
            and exchange_symbol(earlier["symbol"], stamp)[:6] == code, "Wrong prior statement position")
    if not earlier["amount_sha256"]:
        return None
    pages = [int(earlier[v]) for v in ("first_page", "second_page")]
    require(DIGEST.fullmatch(earlier["amount_sha256"]) and min(pages) > 0 and pages[0] != pages[1],
            "No independent prior pages")
    return dict(value=earlier["amount_sha256"], pages=pages, receipt=pin(earlier), basis=earlier["basis"])


def reconcile(views, extra, prior, doc):
    """Separate an unshared reading from a conflict. Keep the previous objection in the latter case."""
    step, value, pages = certify(views, None)
    routes = {}
    if prior:
        routes["previous"] = [prior["value"], prior["pages"]]
    if value and step == 1:
        routes["summary"] = [value, pages]
    for p, layout, token, _ in extra["common"]:
        require(DIGEST.fullmatch(token) and p > 0, "Invalid interval cell")
        found, refs = routes.setdefault("column/" + layout, [token, []])
        require(found == token, "Inconsistent interval cells")
        if p not in refs:
            refs.append(p)
    values = {v for v, _ in routes.values()}
    observations = {r["printed"] for group in views for r in group if r["step"] == 1}
    observations.update(r[3] for group in extra["readers"].values() for r in group)
    if doc["value"]:
        observations.add(doc["value"])
    opposing = extra["conflict"] or extra["prior_conflict"] or len(observations | values) > 1
    printed = next(iter(values)) if len(values) == 1 and not opposing else None
    return dict(current=printed, routes=routes, opposing=opposing, single=bool(observations) and not values,
                coarse=bool(step and step > 1), pages=sorted({p for _, pp in routes.values() for p in pp}))


def extract(base, paths, files, source):
    directory = base.parent / "takeover-20261224" / "filing-readers30"
    entries = registered()
    results = {}
    for path, claim in sorted(files.items()):
        code, period, day, sha = claim
        require(period < day < "20201130" and path[10:20].replace("-", "") == day
                and shutil.disk_usage(directory).free > RESERVE, "Unavailable report or insufficient storage")
        file, checked = resolve(path, paths)
        require(checked == sha and source["general"][path]["source"] == sha, "Different original file")
        caches = sorted(directory.glob("*/" + sha + ".json.gz"))
        store = caches[0].parent if caches else directory / "primary60"
        data, proof = cached(file, sha, store)
        require(proof == source["general"][path]["text"], "Native text did not reproduce")
        original = (annual if period.endswith("1231") else interim)(data, code, period, proof)
        if period.endswith("1231"):
            require(pin(original) == source["annual"][path]["extraction"], "Original annual changed")
        else:
            require(pin(original) == source["general"][path]["extraction"], "Original interim changed")
        record = evidence(data, original)
        prior = check_previous(path, claim, entries.get(path))
        views = [summaries(data["pages"][k], code, period) for k in ("pdfium", "pypdf")]
        merged = reconcile(views, record, prior, source["docs"][path])
        require(all(0 < page <= original["pages"] for page in merged["pages"]), "Invalid physical page")
        results[path] = dict(**merged, views=views, original=prior, columns=record, text=proof, source=sha)
    return results


def update(doc, extra):
    """Make a separate copy for coverage. Retain prior evidence, date and every warning."""
    require(doc["source"] == extra["source"] and not doc["value"], "Cannot overwrite an earlier amount")
    if not extra["current"]:
        return doc
    require(extra["pages"] and DIGEST.fullmatch(extra["current"]) and not extra["opposing"],
            "No unopposed field")
    return dict(doc, value=extra["current"], pages=extra["pages"], supplemental=pin(extra))


def inspect(base):
    source = load(base / AREA / "readings", READING)
    earlier = load(base / AREA / "versions", VERSIONS_PROOF)
    missing, balances, versions = focus(source, earlier)
    details = extract(base, stores(base), missing | balances | versions, source)
    revised = source["docs"].copy()
    for p in missing:
        revised[p] = update(revised[p], details[p])
    quarter = {p: details[p]["columns"]["quarter"] for p in balances}
    require(all(v and v["distance"] != "equal" for v in quarter.values()), "Annual disagreement lost")
    results = []
    for row, previous in zip(source["records"], earlier["records"], strict=True):
        before = assessment(row, source["docs"])
        after = assessment(row, revised)
        require(before == previous and (not before["tests"]["same"] or after["tests"]["same"])
                and before["tests"]["previous_dispute"] == after["tests"]["previous_dispute"],
                "Earlier reading did not reproduce or dispute was lost")
        results.append(after)
    counts = {name: statistics([r for r in results if name == "all" or
                               (r["normal"] if name == "normal" else r["level"] == name)])
              for name in ("all", "normal", "primary_incomplete", "primary_release")}
    fresh = Counter(available=sum(bool(details[p]["current"]) for p in missing),
                    previous=sum(bool(details[p]["original"]) for p in missing),
                    summary=sum("summary" in details[p]["routes"] for p in missing),
                    single=sum(details[p]["single"] for p in missing),
                    conflict=sum(details[p]["opposing"] for p in missing),
                    coarse=sum(details[p]["coarse"] for p in missing))
    return dict(inputs=[READING, VERSIONS_PROOF, *SCOPES], records=results, actual=details,
                counts=counts, quarter=quarter, additional=fresh, **SAFETY)


def report(base=DEFAULT, *, save=False):
    packet = inspect(base)
    require(pin(packet) == PAGES, "Changed primary summary reading")
    if save:
        persist(base / AREA / "pages", packet)
    return dict(proof=pin(packet), cases=packet["counts"], additional=packet["additional"],
                distances=Counter(x["distance"] for x in packet["quarter"].values()), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
