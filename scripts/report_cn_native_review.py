"""Compare original positions and both new readings. Leave historical classification untouched."""
from __future__ import annotations

import argparse
from collections import Counter
import gzip
import json
from pathlib import Path

from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.cn_native_components import AREA, GOOD, ORIGINAL, selection
from scripts.report_cn_component_catalog import DOCUMENTS
from scripts.report_cn_component_geometry import INTERIM, PLAN, packet
from scripts.report_cn_correction_evidence import amount, pin
from scripts.report_cn_interim_characters import AREA as BOXES, EVIDENCE
from scripts.report_cn_native_components import ENGINES, REGISTER
from scripts.report_cn_statement_evidence import require

VERIFIED = "3caf52cbf2b4ad02d32bca55a507cb5591ab680c13a4072bcd429ad4ffdf4677"
# New positions and the competing summary. Signed integer fen from a visual check of each actual page.
VISUAL = {
    "60913307": ("600054", "20120331", 3, "summary", -189255340),
    "61505916": ("000735", "20120630", 2, "summary", 759861000),
    "61702118": ("000735", "20120930", 1, "summary", 588023225),
    "62439058": ("000735", "20130331", 3, "summary", 379065801),
    "1202263835": ("000978", "20160331", 16, "consolidated", -1085860109),
    "1205357323": ("002228", "20180630", 64, "consolidated", 40963480771),
}


def read(base, area, digest):
    path = base / DOCUMENTS / area / (digest + ".json.gz")
    data = json.loads(gzip.decompress(path.read_bytes()))
    require(pin(data) == digest and data["holdout_locked"] and data["strategy_input_approved"] is False
            and data["outcomes_examined"] is False, "Unverified evidence")
    return data


def dual(pairs):
    return any(a != b for a, k in pairs if k == "summary" for b, j in pairs if j == "consolidated")


def positions(spec, original, fresh, native):
    """Keep each reading of each page. A new cell cannot override a competing column."""
    require(spec["digest"] == fresh["source"] == native["source"] == original["digest"]
            and original["checked"] == fresh["previous"] == spec["state"]
            and original["raw"] == spec["prior"] and original["named"] == spec["named"],
            "Changed report evidence")
    text = set(spec["prior"]) & set(native["common"])
    structural = {(p, role) for role, pages in original["initial"].items() for p in pages}
    old = {tuple(loc) for loc in fresh["old"]}
    new = {tuple(loc) for loc in fresh["fresh"]}
    require(old == {(cell["page"], cell["role"]) for cell in original["cells"] if cell["token"] == spec["token"]}
            and new == {(cell["page"], cell["role"]) for cell in fresh["cells"] if cell["token"] == spec["token"]},
            "Different matching positions")
    contrary = original["contrary"] or bool(fresh["different"]) or native["contrary"]
    ok = not contrary and native["complete"]

    def supported(pairs):
        return ok and dual([(p, k) for p, k in pairs if p in text])

    return dict(common=supported(old & new), either=supported(old | new),
                previous=supported(structural | old), combined=supported(structural | old | new),
                contrary=contrary, extra=sorted([list(t) for t in new - old if t[0] in text]),
                missed=len(old - new), pages=sorted(text))


def verify_visual(path, spec, old, fresh, native):
    key = Path(path).stem
    code, end, page, role, value = VISUAL[key]
    cells = [x for x in fresh["cells"] if (x["page"], x["role"]) == (page, role)]
    require(code == spec["code"] and end == spec["period"] and len(cells) == 1
            and cells[0]["token"] == amount(value), "Changed visual cell")
    if key == "60913307":
        require(old["contrary"] and fresh["different"] == [fresh["cells"].index(cells[0])]
                and (page, role, amount(value)) in [(c["page"], c["role"], c["token"]) for c in old["cells"]]
                and amount(-143443427 - 45809913) == spec["token"] == amount(-189253340)
                and [11, "consolidated"] in fresh["shared"] and 11 in native["cited"]
                and amount(value) != spec["token"], "Competing figure no longer retained")
        return "opposing"
    require(cells[0]["token"] == spec["token"] and fresh["added"] == [[page, role]]
            and page in spec["prior"] and page in native["common"] and not old["contrary"]
            and not fresh["different"] and not native["contrary"], "Inconsistent new cell")
    if key == "61702118":
        require(old["initial"] == {"consolidated": [13]} and old["supported"] == [13]
                and native["common"] == [1, 13] and old["checked"] == "insufficient", "Different second page")
        return "second"
    require(old["checked"] == "dual" and page in old["initial"][role], "Original page lost")
    return "repeat"


def month(row, prior, readings):
    require((row["code"], row["cutoff"], row["original"], row["annual"]) ==
            (prior["code"], prior["cut"], prior["primary"], prior["annual"])
            and set(row["paths"]) == set(prior["detail"]) == {"current", "annual", "interim"},
            "Different issuer, period or decision")
    good = (row["complete"] and row["clean"] and not row["contrary"] and row["original"] != "conflict"
            and all(x["link"] in {"direct", "earlier"} for x in prior["detail"].values()))
    papers = [readings[path] for path in row["paths"].values()]
    flags = {k: good and all(p[k] for p in papers) for k in ("common", "either", "previous", "combined")}
    added = (flags["combined"] and not flags["previous"] and row["original"] not in GOOD
             and row["annual"] not in GOOD)
    return dict(code=row["code"], cut=row["cutoff"], primary=row["original"], columns=row["columns"],
                cited=row["cited"], added=added, **flags)


def assemble(base):
    native = read(base, AREA, REGISTER)
    boxes = read(base, BOXES, EVIDENCE)
    interims = packet(base, "interim-geometry", INTERIM, "source", PLAN)["records"]
    targets, _, _, prior = selection(base)
    require(targets.keys() == native["records"].keys() and boxes["records"].keys() == interims.keys()
            and native["original"] == ORIGINAL and boxes["original"] == INTERIM, "Different input sets")
    evidence, inspected = {}, {}
    for path, spec in targets.items():
        result = native["records"][path]
        if path in interims:
            old = interims[path]
            fresh = boxes["records"][path]
            data = positions(spec, old, fresh, result)
            if fresh["added"] or fresh["different"]:
                inspected[Path(path).stem] = verify_visual(path, spec, old, fresh, result)
        else:
            eligible = (spec["state"] == "register" and result["complete"] and not result["contrary"]
                        and len(result["cited"]) >= 2)
            data = dict(common=eligible, either=eligible, previous=eligible, combined=eligible)
        by_reader = {k: len(set(spec["prior"]) & set(spec["named"])
                            & {x[0] for x in result["readers"][k]["positions"]}) for k in ENGINES}
        evidence[path] = dict(data, interim=path in interims, by_reader=by_reader, cited=len(result["cited"]),
                              complete=result["complete"], original=spec["state"], expected=spec["digest"])
    require(set(inspected) == set(VISUAL), "Different visual review set")
    cases = [month(item, label, evidence) for item, label in zip(native["cases"], prior, strict=True)]
    gaps = [(r["code"], r["cutoff"]) for r in native["cases"] if r["original"] in GOOD and r["cited"] < 2]
    missing = sorted({p for row in native["cases"] if row["original"] in GOOD for p in row["paths"].values()
                      if evidence[p]["cited"] < 2})
    return dict(sources=[REGISTER, EVIDENCE, ORIGINAL], records=evidence, visual=inspected, cases=cases,
                gaps=[list(g) for g in gaps], missing=missing, strategy_input_approved=False,
                outcomes_examined=False, holdout_locked=True)


def summarize(packet):
    rows = packet["cases"]
    papers = packet["records"]
    failed = [papers[path] for path in packet["missing"]]
    all_i = [r for r in papers.values() if r["interim"]]
    modes = ("common", "either", "previous", "combined")
    return dict(proof=pin(packet), visual=Counter(packet["visual"].values()), gaps=len(packet["gaps"]),
                missing=len(failed), missed_by={k: sum(r["by_reader"][k] < 2 for r in failed) for k in ENGINES},
                interims={k: sum(r[k] for r in all_i) for k in modes},
                months={k: sum(r[k] for r in rows) for k in modes},
                stronger={k: sum(r[k] and r["columns"] and r["primary"] in GOOD for r in rows) for k in modes},
                newly_supported=[r["cut"] for r in rows if r["added"]],
                codes=sorted({r["code"] for r in rows if r["added"]}),
                input_changes=0, outcomes_examined=False, holdout_locked=True, strategy_input_approved=False)


def report(base, *, save=False):
    packet = assemble(base)
    result = summarize(packet)
    require(result["proof"] == VERIFIED, "Changed reviewed positions")
    if save:
        persist(base / DOCUMENTS / "native-review", packet)
    return result


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
