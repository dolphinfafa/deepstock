"""Reconcile empty-page leads with the original 427 dated uses. No value or version substitution."""
from __future__ import annotations

import argparse
from collections import defaultdict
import json
from pathlib import Path

from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_comparative_leads import AREAS, DEFAULT, FOLDER_NAME, REGISTER, ROOT
from scripts.capture_cn_lead_images import BLANK, LOCATIONS
from scripts.cn_comparative_gaps import LOCKS, load, pin, require
from scripts.report_cn_lead_images import DEST, counts
from scripts.report_cn_lead_inventory import REGISTRY, cohort, combine, fold
from scripts.report_cn_lead_statements import IMAGES


ORIGINAL = "9f065f94432535146c85686b7f8861983c22aab7db8347b95b0da4242dee7c83"


def merge(top, sources, natives, manifest):
    require(sources.keys() == AREAS.keys(), "Missing collection")
    records = {}
    for group, key in sorted(sources.items()):
        data = load(top / DEST, key)
        rows = data["records"]
        require(group == data["group"] and data["single_reader"] and not data["provider_values_used"]
                and not data["input_changes"] and not records.keys() & rows.keys()
                and data["native"] == LOCATIONS[group] and data["schedule"] == BLANK[group]
                and data["audit"] == (IMAGES if group == "additional" else None), "Different OCR evidence")
        for path, row in rows.items():
            f = natives[path]
            code, day, _, kind, _, uses = manifest[path]
            pp = row["pages"]
            require([code, day, kind, uses] == [row[k] for k in ("code", "day", "kind", "uses")]
                    and f["source"] == row["source"] and pp == sorted(set(pp)) and len(pp) == f["empty"]
                    and pp and pp[0] >= 1 and pp[-1] <= f["pages"] and row["full"] == (len(pp) == f["pages"])
                    and set(row["signals"]) == {t for _, t, _ in uses}
                    and all(set(v) <= set(pp) for terms in row["signals"].values() for v in terms.values()),
                    "Different reported period, date or pages")
        require(pin({p: [r["source"], natives[p]["pages"], r["pages"]] for p, r in rows.items()}) == BLANK[group],
                "Changed physical page selection")
        records.update(rows)
    require(records.keys() == {p for p, n in natives.items() if n["empty"]}, "Omitted image or added native page")
    return records


def membership(records, original):
    indices = defaultdict(set)
    signals = defaultdict(dict)
    for path, row in records.items():
        for i, t, role in row["uses"]:
            native = original[i]
            require(native["index"] == i and native["day"] == row["day"] and native["period"] == t
                    and native["role"] == role and path in native["partial"], "Different original role")
            used = row["signals"][t]
            signals[str(i)][path] = sorted(used)
            for key in ("any", *used):
                indices[key].add(i)
            if row["full"]:
                indices["full"].add(i)
    stats = {k: cohort([original[i] for i in sorted(items)]) for k, items in sorted(indices.items())}
    return dict(uses=dict(signals), counts=stats)


def report(base, server, previous, additional, *, save=False):
    keys = dict(server=server, previous=previous, additional=additional)
    root = base / ROOT
    top = root / FOLDER_NAME
    original = load(root / REGISTRY, ORIGINAL)
    claims = load(root / "missing", REGISTER)["records"]
    files, links, manifest = combine(top, LOCATIONS, claims)
    require(original["keys"] == LOCATIONS and original["records"] == fold(files, links, claims),
            "Different native locator scope")
    records = merge(top, keys, files, manifest)
    mapped = membership(records, original["records"])
    stats = counts(records)
    require(stats["signals"]["any"][:2] == [71, 4025] and stats["full"] == 36 and stats["repeat"] == 9
            and all(stats["signals"][k][-1] == v["uses"] for k, v in mapped["counts"].items() if k != "full"),
            "Lost image or original use")
    packet = dict(keys=keys, original=ORIGINAL, pages=stats, mapped=mapped, provider_values_used=False,
                  single_reader=True, **LOCKS)
    proof = pin(packet)
    if save:
        require(persist(top / "image-inventory", packet) == proof, "Different inventory")
    return dict(proof=proof, counts=stats, matched=mapped["counts"], single_reader=True,
                provider_values_used=False, **LOCKS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    for name in AREAS:
        cli.add_argument("--" + name, required=True)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
