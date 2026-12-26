"""Compare the remaining public columns to actual, unrounded supplier amounts on each original date."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from decimal import Decimal
import json
from pathlib import Path

from deepstock.data.store import DataStore
from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.capture_cn_prior_balances import AREA, checked, contexts, request
from scripts.capture_cn_prior_documents import ANCHORS, PAPERS
from scripts.cn_prior_sample import open_register, sample
from scripts.cn_prior_scaled import CODES
from scripts.report_cn_correction_evidence import pin
from scripts.report_cn_prior_annual_matches import INTERIMS
from scripts.report_cn_prior_balances import MANIFEST, PARENT, exact, token
from scripts.report_cn_prior_matches import PROOFS
from scripts.report_cn_prior_pages import CELLS, PAGES, PREFIX, sheet
from scripts.report_cn_prior_sources import active
from scripts.report_cn_statement_evidence import require

LITERALS = {"server": "9041a7e460f7cb219db1c616f9b587bc74605f56d3370edb2f132870bcba1d5e",
            "quantitative": "fe6dfa473f8daba06fe54dd445871d87c3467246eef85d57ae7d2677325fc051"}


def pages(base, rows):
    links = {}
    for host, key in LITERALS.items():
        packet = open_register(base / PAPERS / "pages", key)
        proof, _, _ = PROOFS[host]
        original = open_register(base / PAPERS / "readings", proof)
        require(packet["host"] == host and packet["sheet"] == CELLS and packet["evidence"] == proof,
                "Changed manual check or document proof")
        for i, pos in packet["records"].items():
            cell = rows[int(i)]
            path = pos["path"]
            require(i not in links and PREFIX + path == cell["source"] and pos["page"] == int(cell["page"])
                    and original["ledger"][path][0] == pos["digest"] and set(pos["hits"]) == {"pdfium", "pypdf"}
                    and sum(bool(v) for v in pos["hits"].values()) == pos["readings"], "Changed page or position")
            links[i] = pos
    require(set(links) == {str(i) for i in range(len(rows))}, "Missing public position")
    result = defaultdict(list)
    for i, r in enumerate(rows):
        result[r["code"], r["period"]].append(dict(r, **links[str(i)]))
    return result


def index(base, rows):
    root = base / AREA
    refs = json.loads((root / "all.json").read_bytes())
    require(pin(refs["records"]) == refs["sources"] == MANIFEST, "Different income fields")
    contexts_by_type = contexts(base)
    store = DataStore(root)
    lookup = defaultdict(list)
    for code in sorted({r["item"][0] for r in rows}):
        data, version = checked(root, store, contexts_by_type, code, "4")
        require(version == refs["records"][request(code, "4").key], "Changed original comparative literals")
        for item in data:
            lookup[code, item["end_date"], item["f_ann_date"], "4"].append(item)
    return lookup


def printed(terms, positions):
    """Roles come from the fixed public page. Keep a later report distinct even if a number repeats."""
    evidence = {}
    for r in terms:
        flag, value = str(r["update_flag"]), r[PARENT]
        require(flag in ("0", "1") and flag not in evidence, "Unexpected update flag")
        hits = defaultdict(list)
        for column in positions:
            if value is not None and value == Decimal(column["value"]):
                hits[column["stage"]].append([column["role"], column["readings"]])
        evidence[flag] = dict(hits)
    require(set(evidence) == {"0", "1"}, "Expected two competing flags")
    return evidence


def describe(record, linked, positions, terms, identity):
    item = record["item"]
    code, fiscal, first, old, publication, _, end, _, current, now, _ = item
    require(item == linked["item"] and publication == now and publication < end,
            "An intervening publication must be treated separately")
    current_day, current_token, *_ = active(record["current"][-1])
    require(current_day == now, "Different current income date")
    outcomes = printed(terms, positions)
    full, changed = [], []
    for pos in positions:
        path, stage, role = pos["path"], pos["stage"], pos["role"]
        source = identity[path]
        directory = linked["version"][stage.removeprefix("later_")]
        earlier = stage.endswith("prior")
        period = fiscal if earlier else current
        day = first if earlier else publication
        require(source["code"] == code[:6] == pos["code"] and source["period"] == period
                and source["day"] < end and fiscal == pos["period"], "Changed issuer, horizon or period")
        if stage.startswith("later_"):
            require(path in directory["revisions"] and source["day"] > day, "Invalid later publication")
            changed.append(role)
        else:
            require(directory["own"] == [path] and source["day"] == day, "Different original filing")
            full.append(pos["readings"] == 2)
        if stage in ("prior", "current"):
            require(token(Decimal(pos["value"])) == (old if earlier else current_token),
                    "Changed current or earlier public amount")
    present = {k for k, m in outcomes.items() if m.get("comparison")}
    later = {k for k, m in outcomes.items() if m.get("later_comparison")} - present
    dual = {k for k, m in outcomes.items() if any(n == 2 for _, n in m.get("comparison", []))}
    prior = {k for k, m in outcomes.items() if m.get("prior")}
    return dict(item=item, flags=outcomes, on_date=sorted(present), revision=sorted(later), older=sorted(prior),
                two_readers=sorted(dual), all_dual=all(full), separate=changed, state=linked["own"],
                prior_title=identity[linked["version"]["prior"]["own"][0]]["title"],
                names=linked["names"], printed_precision=sorted({p["unit"] for p in positions}))


def summary(rows):
    pairs = {}
    for r in rows:
        key = tuple(r["item"][:6])
        other = pairs.setdefault(key, r)
        require(all(r[k] == other[k] for k in ("on_date", "revision", "older", "two_readers", "flags")),
                "Changing same-paper evidence")
    def totals(group):
        return dict(count=len(group), both_readers=sum(r["all_dual"] for r in group),
                    present=Counter("+".join(r["on_date"]) or "absent" for r in group),
                    later=sum(bool(r["revision"]) for r in group),
                    same_readers=Counter("+".join(r["two_readers"]) or "absent" for r in group),
                    candidates=sum(len(r["on_date"]) for r in group),
                    either=sum(len(set(r["older"] + r["on_date"] + r["revision"])) for r in group))
    return dict(pairs=totals(pairs.values()), uses=totals(rows))


def report(base=DEFAULT.parent, save=False, path=PAGES):
    links = open_register(base / ANCHORS / "linked", INTERIMS)
    public = pages(base, sheet(path))
    selected = [(r, item) for r, item in zip(sample(base), links["records"], strict=True)
                if item["group"] == "ambiguous" and r["item"][0][:6] not in CODES]
    require(len(selected) == 45 and {(r["item"][0][:6], r["item"][1]) for r, _ in selected} == public.keys(),
            "Different remaining issuer-months")
    sources = index(base, [r for r, _ in selected])
    records = [describe(r, item, public[r["item"][0][:6], r["item"][1]],
                        exact(sources, r, "comparison"), links["identity"]) for r, item in selected]
    packet = dict(original=INTERIMS, pages=LITERALS, sheet=CELLS, source=MANIFEST, records=records,
                  manual_columns=True, strategy_input_approved=False, holdout_locked=True, returns_examined=False)
    if save:
        persist(base / PAPERS / "pages", packet)
    return dict(summary(records), proof=pin(packet), manual_columns=True,
                strategy_input_approved=False, holdout_locked=True, returns_examined=False)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    args = cli.parse_args()
    print(json.dumps(report(args.base, args.save), sort_keys=True))
