"""Two independent PDF readers on the same 2,069 retained development reports. Host-local only."""
from __future__ import annotations

import argparse
from collections import Counter
import gzip
import json
import logging
from pathlib import Path

from deepstock.research.portfolio.adapters.cn import exchange_symbol
from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.cn_prior_text import VERSIONS
from scripts.cn_public_reports import resolve
from scripts.report_cn_component_catalog import DOCUMENTS, roots
from scripts.report_cn_component_geometry import GOOD, INTERIM, PLAN, packet
from scripts.report_cn_contemporary_identity import GEOMETRY
from scripts.report_cn_correction_evidence import pin
from scripts.report_cn_identity_residuals import retained
from scripts.report_cn_interim_pages import TERMS, scope
from scripts.report_cn_revised_amounts import reviewed
from scripts.report_cn_statement_evidence import require

ORIGINAL = "854db3225632a8908a43b5d6be406ad50af3c07b90c3cefefd50c6d132357fd8"
ENGINES = ("pdfium", "pypdf")
AREA = "component-native"


def selection(base):
    paper = packet(base, "component-geometry", GEOMETRY, "interim", INTERIM)
    original = retained(base, ORIGINAL)
    history = reviewed(base)
    rows, specs, _ = scope(history["reviewed"])
    interim = packet(base, "interim-geometry", INTERIM, "source", PLAN)["records"]
    require(len(rows) == 3372 and len(specs) == 2069 and paper["reports"].keys() == specs.keys()
            and pin(specs) == TERMS and sum(r["primary"] in GOOD for r in original["results"]) == 2961,
            "Changed development set")
    status = {}
    for case, layer, label in zip(rows, paper["cases"], original["results"], strict=True):
        require((case["c"], case["cut"]) == (layer["code"], layer["cut"]) == (label["code"], label["cut"]),
                "Changed issuer or cutoff")
        for role, item in layer["sources"].items():
            path = item["path"]
            state = [item["shared"], item["supplement"], item["state"]]
            require(case["parts"][role]["releases"][0][3] == path and status.setdefault(path, state) == state,
                    "Changed component")
    plan = {}
    for path, (symbol, period, day, token, grade) in sorted(specs.items()):
        source = paper["reports"][path]
        identity = history["identities"][path]
        code = exchange_symbol(symbol, day)[:6]
        require(path[10:20].replace("-", "") == day == identity["day"] and identity["status"] == "unmarked"
                and code == source["code"] == identity["code"] and token == source["token"]
                and period == source["period"] == identity["period"] and period < day
                and history["documents"][path]["digest"] == source["digest"], "Different original report")
        prior = sorted({int(loc[0]) for loc in source["found"]})
        named = sorted(set(interim[path]["named"] if path in interim else source["original"]))
        shared, supplement, state = status[path]
        require(not shared or len(set(prior) & set(named)) >= 2, "Different named pages")
        plan[path] = dict(named=named, prior=prior, digest=source["digest"], code=code, period=period, day=day,
                          token=token, grade=grade, state=state, entire=not shared, supplement=supplement)
    require(len(interim) == 1639 and sum(len(t["prior"]) for t in plan.values()) == 7489
            and sum(len(t["named"]) for t in plan.values()) == 4619 and sum(t["entire"] for t in plan.values()) == 73,
            "Different page selection")
    return plan, rows, paper["cases"], original["results"]


def pages(target, total):
    wanted = {1, 2, *target["named"], *target["prior"]}
    require(2 <= total <= 600 and 1 <= min(wanted) <= max(wanted) <= total, "Citation outside file")
    return sorted(wanted) if not target["entire"] else list(range(1, total + 1))


def extract_one(path, target, mode):
    import pypdf
    import pypdfium2

    require([str(pypdfium2.PYPDFIUM_INFO), pypdf.__version__] == VERSIONS and mode in ENGINES,
            "Different PDF software")
    logging.getLogger("pypdf").setLevel(logging.ERROR)
    first = mode == "pdfium"
    text, failed = {}, {}
    doc = pypdfium2.PdfDocument(str(path)) if first else pypdf.PdfReader(str(path), strict=False)
    try:
        total = len(doc) if first else len(doc.pages)
        for number in pages(target, total):
            try:
                if first:
                    page = doc[number - 1]
                    try:
                        content = page.get_textpage()
                        try:
                            value = content.get_text_bounded()
                        finally:
                            content.close()
                    finally:
                        page.close()
                else:
                    value = doc.pages[number - 1].extract_text()
                text[str(number)] = value.replace("\r\n", "\n").replace("\r", "\n")
            except Exception as exc:
                failed[str(number)] = type(exc).__name__
    finally:
        doc.close()
    return dict(total=total, pages=text, issues=failed)


def cached(path, target, store, *, refresh=False):
    key = dict(digest=target["digest"], selection=pin(target), engines=VERSIONS)
    location = store / (pin(key) + ".json.gz")
    if refresh or not location.exists():
        record = {label: extract_one(path, target, label) for label in ENGINES}
        data = dict(**key, readings=record)
        item = dict(body=data, proof=pin(data))
        if not location.exists():
            temp = location.with_suffix(".tmp")
            with temp.open("xb") as writer:
                writer.write(gzip.compress(json.dumps(item, ensure_ascii=False).encode(), compresslevel=4, mtime=0))
            temp.replace(location)
        require(json.loads(gzip.decompress(location.read_bytes())) == item, "Different PDF reading on replay")
    item = json.loads(gzip.decompress(location.read_bytes()))
    body = item["body"]
    require(pin(body) == item["proof"] and all(body[k] == v for k, v in key.items())
            and set(body["readings"]) == set(ENGINES), "Changed local readings")
    total = body["readings"]["pdfium"]["total"]
    for d in body["readings"].values():
        require(d["total"] == total and set(d["pages"]).isdisjoint(d["issues"])
                and set(d["pages"]) | set(d["issues"]) == {str(n) for n in pages(target, total)},
                "Different physical pages")
    return body["readings"], item["proof"]


def iterate(base, cache, selection, *, refresh=False, progress=False):
    cache.mkdir(mode=0o700, parents=True, exist_ok=True)
    stores = roots(base) + [base / DOCUMENTS]
    for i, (path, target) in enumerate(selection.items(), 1):
        file, version = resolve(path, stores)
        require(version == target["digest"], "Unverified original receipt")
        if progress and (i == 1 or i % 100 == 0):
            print(json.dumps(dict(paper=i, total=len(selection))), flush=True)
        readings, identity = cached(file, target, cache, refresh=refresh)
        yield path, readings, identity


def prepare(base, cache, *, refresh=False, progress=False):
    plan = selection(base)[0]
    sources, totals = {}, Counter()
    for path, texts, proof in iterate(base, cache, plan, refresh=refresh, progress=progress):
        first = texts["pdfium"]
        n = len(pages(plan[path], first["total"]))
        totals.update(dict(files=1, selected=n, total=first["total"], expanded=n if plan[path]["entire"] else 0))
        for mode, r in texts.items():
            totals[mode + "_errors"] += len(r["issues"])
            totals[mode + "_empty"] += sum(not text.strip() for text in r["pages"].values())
        sources[path] = proof
    return dict(geometry=GEOMETRY, original=ORIGINAL, choices=pin(plan), receipts=pin(sources), totals=totals,
                holdout_locked=True, outcomes_examined=False, strategy_input_approved=False)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--cache", type=Path, required=True)
    cli.add_argument("--refresh", action="store_true")
    cli.add_argument("--progress", action="store_true")
    print(json.dumps(prepare(**vars(cli.parse_args())), sort_keys=True))
