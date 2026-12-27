"""Separate held and unheld public issuer covers using only dated names, periods and PDF paths."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from deepstock.data.store import write_json
from scripts.capture_cn_advanced_documents import observation, validate_manifest
from scripts.capture_cn_comparative_documents import ROOT, locations
from scripts.capture_cn_comparative_leads import FOLDER_NAME
from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.cn_comparative_gaps import LOCKS, load, pin, require
from scripts.cn_comparative_issuer import AREA, directory
from scripts.cn_public_reports import resolve


SELECTION = "53cc8a6a367e0814c3a03f095831688926a5e6000a8bbbc0ca6a9c27cc446600"
QUANT = "7c3d01d62bd07441f2afa8d48c3e6c2775949f254cf80d65a6bd01089c4d7e4f"


def roots(base, group):
    if group == "additional":
        return [base / AREA]
    require(group in ("previous", "server"), "Unknown collection host")
    a = locations(base, group)
    if group == "previous":
        a.extend([base / ROOT, base / ROOT / "large", base / ROOT / FOLDER_NAME])
    return list(dict.fromkeys(a))


def inventory(rows):
    label = [len(rows), sum(v[-1] for v in rows.values()), pin(rows)]
    validate_manifest(rows, label, earliest="20091231")
    require(all(e[0][-4:] in ("0630", "1231") for e in rows.values()), "Unexpected cover period")
    return label


def classify(base, rows, host):
    require(host in ("previous", "server"), "Unknown host")
    found, left, receipts = {}, {}, {}
    folders = roots(base, host)
    rest = [p.parent for p in sorted(base.glob("cn-*/pdf"))
            if p.parent != base / AREA and p.parent not in folders]
    for path, entry in sorted(rows.items()):
        file = resolve(path, folders)
        if file:
            found[path] = entry
            receipts[path] = observation(*file)
        else:
            require(not resolve(path, rest), "Original retained at another site")
            left[path] = entry
    return found, left, receipts


def server(base):
    selected = load(base / AREA / "selected", SELECTION)
    copy, _, (_, _, _, catalog, covers) = directory(base)
    require(selected == copy and not selected["provider_values_used"], "Different earlier selection")
    shared, remaining = {}, {}
    for p, item in selected["selected"].items():
        if p in covers:
            require(catalog[p] == item, "Changed retained identity cover")
        dest = shared if p in covers else remaining
        dest[p] = [item["period"], item["code"], item["kb"]]
    held, quant, receipts = classify(base, remaining, "server")
    return dict(shared=shared, server=held, quantitative=quant), receipts


def quantitative(base):
    rows = json.loads((base / AREA / "quantitative.json").read_bytes())
    require(pin(rows) == QUANT, "Different quantitative list")
    inventory(rows)
    held, left, receipts = classify(base, rows, "previous")
    return dict(previous=held, additional=left), receipts


def freeze(top, name, records):
    path = top / (name + ".json")
    if not path.is_file():
        write_json(path, records)
    require(json.loads(path.read_bytes()) == records, "Changed path inventory")


def report(base, host, *, save=False):
    require(host in ("server", "quantitative"), "Invalid collection host")
    groups, held = (server if host == "server" else quantitative)(base)
    manifests = {k: inventory(v) for k, v in groups.items()}
    require(sum(len(group) for group in groups.values()) == len(set().union(*(g.keys() for g in groups.values()))),
            "Repeated original")
    if save:
        for key, rows in groups.items():
            freeze(base / AREA, key, rows)
    return dict(proof=pin(groups), host=host, receipts=pin(held), manifests=manifests,
                maximum={k: max((r[2] for r in g.values()), default=0) for k, g in groups.items()},
                provider_values_used=False, **LOCKS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("host", choices=["server", "quantitative"])
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
