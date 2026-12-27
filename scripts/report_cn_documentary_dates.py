"""Verify original issuer disclosures for the 97 documentary months and isolate all later notices."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

from deepstock.research.portfolio.adapters.cn import exchange_symbol
from scripts.audit_cn_statement_timeline import persist
from scripts.cn_dated_evidence import document, fact
from scripts.cn_missing_directory import ORIGINAL, REPLAY, directory, reconcile
from scripts.cn_missing_earnings import MISSING, pin, require, roles
from scripts.report_cn_component_grid import GRID, grid
from scripts.report_cn_component_profiles import TERMS, conditions
from scripts.report_cn_component_terms import INCOMPLETE, by_key, load
from scripts.report_cn_missing_chronology import documentary_status
from scripts.report_cn_turnover_suspensions import SAFETY
from scripts.report_cn_turnover_windows import AREA, DEFAULT

IPO = "812f500c23a76c248c865819a39e72b52e3a46fd6fdcf53acb2580a1dba9fb20"
MODES = {
    "former_periods_verified": "former",
    "other_periods_verified": "other",
    "earlier_original_verified": "independent_original",
    "different_comparative": "restated_basis",
    "prior_comparison_only": "comparative_only",
}
NOTICE = "finalpage/2012-08-18/61440883.PDF"


def cutoff_terms(key, docs, extra):
    """Build a separate witness for four terms. Leave the original comparative unchanged."""
    code, cut = key
    periods = roles(docs["current"]["period"])
    require({k: v["period"] for k, v in docs.items()} == periods, "Noncontiguous or missing periods")
    for term in docs.values():
        require(term["published"] < cut and term["code"] == exchange_symbol(code, term["published"])
                and term["citations"] and term["published"] == term["citations"][0]["issued"]
                and all(term["published"] <= p["issued"] < cut for p in term["citations"]),
                "Wrong filing identity or day")
    earlier = docs.get("interim", {})
    if earlier.get("source") != "former_comparative":
        return docs
    require(pin(extra) == ORIGINAL and code == extra["code"] == "601268.SH"
            and earlier["period"] == extra["period"] == "20100930" and extra["issued"] == "20101022"
            and earlier["published"] == docs["current"]["published"] == "20111025"
            and earlier["token"] == extra["token"], "Earlier quarterly report differs")
    paper = document(extra["path"], extra["issued"], extra["receipt"][0], extra["pages"])
    alternate = fact(code, cut, extra["period"], extra["issued"], extra["token"], "former_original", [paper])
    return {**docs, "interim": alternate}


def identify(key, classification, docs):
    code, cut = key
    current = docs["current"]
    period, issued = current["period"], current["published"]
    mode = MODES.get(classification)
    if code == "001872.SZ":
        require(all(t["code"] == "000022.SZ" for t in docs.values()) and
                ((period in {"20180331", "20180630"} and mode == "restated_basis") or
                 (period == "20180930" and mode == "other")), "Wrong former key or comparison period")
    elif code == "002052.SZ":
        if period == "20120331":
            require(mode == "other", "Wrong historical classification")
        else:
            ids = [Path(v["path"]).stem for v in current["citations"]]
            require(classification == "cancellation_warning", "Changed caution")
            if period == "20120630":
                require(ids == ["61427693", "61440884"] and issued == "20120816"
                        and current["citations"][1]["issued"] == "20120818" < cut, "Missing half-year replacement")
                return "forecast_notice"
            require(period == "20120930" and ids == ["61701446"] and issued == "20121025" and cut < "20140819",
                    "Wrong October source or later date")
            return "later_correction"
    elif code == "601558.SH":
        term = docs["interim"]
        require(mode == "comparative_only" and term["source"] == "prior_comparison" and
                term["period"] == "20100930" and issued == term["published"] == "20111031" < cut < "20120411"
                and term["citations"][0]["path"] == "finalpage/2011-10-31/60140358.PDF", "Backdated prior comparison")
    else:
        require(code in {"600087.SH", "601268.SH"} and mode in {"former", "independent_original"}
                and all(v["source"] == "former_original" for v in docs.values()), "Wrong former lifetime")
    return mode


def monthly(base, checked, cases, terms, selectors):
    raw = by_key(checked["records"], "code", 97)
    earlier = {r["cutoff"]: r for r in checked["repeated"]}
    missing = load(base / MISSING / "lookup", INCOMPLETE)
    previous = by_key(missing["records"], "code", 240)
    require(len(earlier) == len(checked["repeated"]) == 4, "Wrong earlier reports")
    records, review = [], []
    for row, _, docs in cases:
        code, cut = key = (row["code"], row["cutoff"])
        sample, income = selectors.pop(key), terms.pop(key)
        registered = previous.pop(key)
        label = registered["evidence"]
        require(income == [row["status"], bool(row["cautions"]), label], "Wrong month or original warning")
        marker = dict(code=code, cutoff=cut, normal_quoted=sample, evidence=label)
        if not docs:
            require(label == "no_prior_annual" and not row["documentary_sum"] and key not in raw,
                    "Annual report visible too late")
            records.append(dict(code=code, cutoff=cut, terms={}, status="annual_unavailable"))
            review.append(dict(marker, mode="annual_" + row["status"], cautions=[]))
            continue
        matched = raw.pop(key)
        require(registered["source"] == matched["reference"] == row["evidence"]
                and label == documentary_status(matched), "Changed chronology record")
        witness = cutoff_terms(key, docs, checked["added"])
        mode = identify(key, label, witness)
        proof = row["documentary_sum"]
        if mode == "independent_original":
            check = earlier.pop(cut)
            require(check["earlier"] == check["historical"] == proof and check["original"] == witness["interim"]["token"],
                    "Different signed result for independent comparison")
        # Title flags, later corrections and sample masks are kept out of the historical lookup.
        notices = [NOTICE] if mode == "forecast_notice" else []
        records.append(dict(code=code, cutoff=cut, terms=witness, signed=proof, public_notices=notices,
                            status="documentary_only"))
        review.append(dict(marker, mode=mode, cautions=row["cautions"], reference=row["evidence"]))
    require(not any((raw, earlier, previous, terms, selectors)), "Unreconciled historical keys")
    return records, review


def inspect(base):
    cases, keys, papers, refs = directory(base)
    checked = reconcile(base, cases, keys, papers, refs)
    require(pin(checked) == REPLAY, "Changed directory or signed calculation")
    ipo = load(base / MISSING / "ipo_check", IPO)
    require(ipo["audited_end"] == "20100630" and not ipo["prior_term_found"] and ipo["comparative"] == "20111031",
            "Verify the pre-listing evidence again")
    rows = grid(base)["entries"]
    focus = conditions(rows)["normal_quoted"]
    checks = load(base / AREA / "component_terms", TERMS)
    inputs = {(c, d): v for c, d, v, _ in checks["records"] if v and v[2]}
    mask = {(c, d): bool(focus[i]) for i, (c, d, *_) in enumerate(rows) if (c, d) in inputs}
    require(int(focus.sum()) == 231696 and len(inputs) == len(mask) == 240 and sum(mask.values()) == 140,
            "Different original population")
    records, review = monthly(base, checked, cases, inputs, mask)
    return dict(originals=records, retrospective=review, sources=[GRID, TERMS, REPLAY, INCOMPLETE, IPO], **SAFETY)


def describe(packet, symbol=None, cutoff=None):
    require(bool(symbol) == bool(cutoff), "Supply issuer and cutoff together")
    rows = by_key(packet["originals"], "code", 240)
    if symbol:
        require((symbol, cutoff) in rows, "Outside the frozen development gaps")
        return dict(record=rows[symbol, cutoff])
    summaries = {}
    review = by_key(packet["retrospective"], "code", 240)
    require(rows.keys() == review.keys(), "Different retrospective population")
    for name in ("all", "normal_quoted"):
        keys = [k for k in rows if name == "all" or review[k][name]]
        documents = [k for k in keys if rows[k]["terms"]]
        terms = [v for k in documents for v in rows[k]["terms"].values()]
        summaries[name] = dict(n=len(keys), documentary=len(documents), terms=len(terms),
                               versions=len({p["path"] for v in terms for p in v["citations"]}),
                               annual_only=sum(len(rows[k]["terms"]) == 1 for k in documents),
                               cautions=sum(bool(review[k]["cautions"]) for k in documents),
                               modes=Counter(review[k]["mode"] for k in keys))
    require([list(summaries[k][x] for x in ("documentary", "cautions")) for k in summaries] == [[97, 17], [45, 14]],
            "Wrong documentary controls")
    return summaries


def report(base, *, save=False, symbol=None, cutoff=None):
    packet = inspect(base)
    summary = describe(packet, symbol, cutoff)
    if save:
        require(persist(base / MISSING / "documentary_dates", packet) == pin(packet), "Changed dated check")
    return dict(proof=pin(packet), **summary, **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    cli.add_argument("--symbol")
    cli.add_argument("--cutoff")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
