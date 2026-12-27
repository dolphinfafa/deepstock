"""Offline trace from an exceptional issuer-month to signed components and supporting public pages."""
from __future__ import annotations

import argparse
from collections import Counter
import gzip
import json
from pathlib import Path

from deepstock.research.portfolio.adapters.cn import exchange_symbol
from scripts.audit_cn_statement_timeline import persist
from scripts.cn_dated_evidence import (
    FORMER_PROOF, LAYOUT, ORIGINAL, PROOF, REGISTER as NATIVE, document, fact, former, primary,
)
from scripts.cn_release_stream import DIGEST, day, roles
from scripts.report_cn_component_catalog import WHOLE
from scripts.report_cn_filing_checks import FILINGS_SHA
from scripts.report_cn_release_stream import (
    AREA, DEFAULT, DEVELOPMENT, EXTRA, REGISTER as STREAM, pin, require,
)
from scripts.report_cn_residual_terms import AREA as LEGACY, REGISTER as OLDER
from scripts.report_cn_revised_amounts import reviewed

REGISTER = "9d708222fb11c41b568ac72975aa1d6ff62c8991a44c175211ceef96fc0e2667"
COVERAGE = {
    "two_readers": 2930, "manual": 31, "annual_only": 54, "other_evidence": 357, "release_warning": 322,
    "same_amount": 826, "other": 781, "comparative": 420, "new_period": 351, "advanced_period": 2099,
    "prior_clean": 9, "prior_caution": 17, "former_original": 67, "former_comparative": 4,
    "same_day": 27, "later": 116,
}


def load(folder, proof):
    packet = json.loads(gzip.decompress((folder / (proof + ".json.gz")).read_bytes()))
    require(pin(packet) == proof and packet["holdout_locked"] and not packet["strategy_input_approved"]
            and not packet["outcomes_examined"], "Changed original evidence")
    return packet


def keyed(rows, code, cut):
    mapped = {(item[code], item[cut]): item for item in rows}
    require(len(mapped) == len(rows), "Duplicate historical review key")
    return mapped


def earlier_case(original, extra, archive):
    code, cut = original["c"], original["cut"]
    require((code, cut, original["trailing_sha256"]) == (extra["code"], extra["cutoff"], extra["signed"])
            and set(original["warnings"]) <= set(extra["issues"]), "Different earlier disclosure")
    facts = {}
    for role, p, stamp, token, source, _ in original["terms"]:
        papers = []
        for path in extra["disclosures"][role]:
            issuer, digest = archive["versions"][path]
            issued = path[10:20].replace("-", "")
            info = archive["facts"][Path(path).stem]
            column = info["column"] - 1
            pages = [info["pages"][0], info["pages"][2]]
            if source == "prior_comparison":
                require(role == "interim" and p == "20100930" and Path(path).stem == "60140358"
                        and stamp == "20111031" and column == 2, "Wrong comparative date, column or year")
                pages = [6, 14, 15]
                column += 1
            require(info["signed"][column] == token and issuer == exchange_symbol(code, issued)[:6],
                    "Incorrect historical company or amount")
            papers.append(document(path, issued, digest, pages))
        facts[role] = fact(code, cut, p, stamp, token, source, papers)
    return dict(group="prior_caution" if extra["issues"] else "prior_clean", facts=facts,
                signed=extra["signed"], issues=extra["issues"])


def check_terms(cut, current, terms, signed):
    """The only permitted differences are a missing dated component and its own distinct evidence."""
    roles_by_name = {r[0]: r for r in current}
    require(len(roles_by_name) == len(current) == len(terms)
            and {r[0]: r[1] for r in terms} == roles(roles_by_name["current"][1]), "Changed component roles")
    missing = []
    for role, p, stamp, token, source, _ in terms:
        match = roles_by_name[role]
        require(match[1] == p, "Displaced fiscal period")
        if source == "feed":
            require([stamp, token] == match[2:4] and p < stamp < cut and DIGEST.fullmatch(token),
                    "Changed signed term or publication date")
        else:
            require(source in ("unavailable", "prior_original", "prior_comparison") and match[2:4] == [None, None],
                    "Cannot replace an existing term")
            if source == "unavailable":
                require(stamp is None and token is None, "Unavailable filing supplied an amount")
            else:
                require(p < stamp < cut and DIGEST.fullmatch(token), "Wrong date for public term")
            missing.append(source)
    require(len(missing) <= 1 and bool(missing) == (signed is None), "Different missing terms")
    return missing


def record(code, cutoff, group, evidence, controls):
    papers = evidence.get("facts", {})
    if papers:
        require(roles(papers["current"]["period"]) == {role: item["period"] for role, item in papers.items()}
                and all(item["code"] == exchange_symbol(code, item["published"]) and item["published"] < cutoff
                        for item in papers.values()) and DIGEST.fullmatch(evidence["signed"]), "Unverified public amount")
        if controls:
            require(evidence["signed"] == controls["trailing_sha256"]
                    and {x[0]: x[1:4] for x in controls["terms"]} ==
                    {k: [v["period"], v["published"], v["token"]] for k, v in papers.items()},
                    "Wrong release in a public document")
    result = dict(code=code, exchange_code=exchange_symbol(code, cutoff), cutoff=cutoff, history=group,
                  status=evidence["group"], strong_columns=evidence.get("strong") if papers else None,
                  cautions=sorted(set(evidence.get("issues", [])) | set(controls["warnings"] if controls else [])),
                  documents=papers, documentary_sum=evidence.get("signed") if papers else None)
    if result["status"] in ("same_day", "later"):
        require(not papers and controls["trailing_sha256"] is None, "Late annual supplied a trailing amount")
    return result


def assemble(base):
    source = load(base / AREA / "stream", STREAM)
    checks = load(base / EXTRA.name / "review", WHOLE)
    details = load(base / LEGACY / "review", OLDER)
    require(source["source"] == checks["upstream"] == DEVELOPMENT and checks["scope"] == "development",
            "Changed observation window")
    mapping = keyed(checks["records"], "c", "cut")
    earlier = keyed(details["cases"], "code", "cutoff")
    receipts = primary(base)
    release = keyed([r for r in reviewed(base)["reviewed"] if r["cohort"] == "strict"], "c", "cut")
    former_keys = {(c, d) for c, d, group, *_ in source["records"] if group == "absent"}
    former_reports = former(base, former_keys)
    records, gaps, seen, review = [], Counter(), set(), {}
    for code, cut, group, proposed, identity in source["records"]:
        if group == "original_complete":
            continue
        key = code, cut
        require(key not in seen and cut <= "20201130", "Repeated or sealed month")
        seen.add(key)
        data = source["versions"][identity]
        name, original, sums, alert = data
        require(name == code and pin(data) == identity and all(not v[2] or v[2] < cut for v in original["joined"]),
                "Different dated observation")
        controls = mapping.get(key)
        if controls:
            category = controls["category"]
            missing = check_terms(cut, original["joined"], controls["terms"], sums["joined"])
            require(proposed == (category == "strict") and (missing or sums["joined"] == controls["trailing_sha256"]),
                    "Changed monthly computation")
            if category == "strict":
                require(not missing and not alert and controls["old_gap"] and not controls["warnings"]
                        and release[key]["signed"] == sums["joined"], "Unresolved primary terms")
                candidate = receipts.get(key)
                if candidate is None:
                    candidate = dict(group="release_warning", issues=release[key]["issues"])
                require(candidate.get("signed", sums["joined"]) == sums["joined"], "Changed verified total")
            elif category in ("prior_original", "prior_comparison"):
                require(missing == [category], "Different residual issue")
                candidate = earlier_case(controls, earlier[key], details)
            elif category in ("same_day", "later"):
                require(missing == ["unavailable"] and controls["trailing_sha256"] is None,
                        "Missing report may not supply a number")
                unavailable, = [x for x in controls["terms"] if x[4] == "unavailable"]
                require(unavailable[:2] == ["annual", "20191231"] and day(unavailable[5]) >= cut
                        and (unavailable[5] == cut) == (category == "same_day"), "Changed 2019 annual availability")
                gaps[category] += 1
                candidate = dict(group=category)
            else:
                require(not missing and category in {"new_period", "other", "comparative", "same_amount"},
                        "Unknown historical issue")
                candidate = dict(group=category)
        elif group == "absent":
            require(not any(original.values()) and not proposed, "Unexpected early listing entries")
            candidate = former_reports[key]
        else:
            require(group == "advanced_period" and not proposed and sums["joined"] and sums["1"],
                    "Unexpected extra review case")
            candidate = dict(group=group)
        value = record(code, cut, group, candidate, controls)
        item = [identity, value.pop("documents")]
        signature = pin(item)
        require(review.setdefault(signature, item) == item, "Ambiguous evidence pointer")
        records.append(dict(value, evidence=signature))
    require(len(records) == len(seen) == 8411 and seen == set(mapping) | former_keys |
            {(c, d) for c, d, g, *_ in source["records"] if g == "advanced_period"}
            and set(receipts) <= set(release) <= seen and set(earlier) <= seen and len(release) == 3694
            and Counter(r["status"] for r in records) == COVERAGE and gaps == {"same_day": 27, "later": 116},
            "Different exception population")
    return dict(records=records, references=review, upstream=[STREAM, WHOLE, ORIGINAL, NATIVE, LAYOUT, PROOF, OLDER,
                                                           FILINGS_SHA, FORMER_PROOF],
                holdout_locked=True, outcomes_examined=False, strategy_input_approved=False, input_changes=0)


def explain(packet, source, code, cutoff):
    """Return public locations and dates, excluding provider amounts, future references and private paths."""
    require(day(cutoff) <= "20201130" and pin(source) == STREAM and pin(packet) == REGISTER, "Unverified evidence")
    selected = [r for r in packet["records"] if code in (r["code"], r["exchange_code"]) and r["cutoff"] == cutoff]
    require(len(selected) == 1, "No matching observation in this exception register")
    row = selected[0]
    material = packet["references"][row["evidence"]]
    ref, parts = material
    require(pin(material) == row["evidence"] and source["versions"][ref][0] == row["code"], "Unverified reference")
    contents = {}
    for role, p, stamp, _, sources, comparison, _ in source["versions"][ref][1]["joined"]:
        require((not stamp or stamp < cutoff) and (not comparison or comparison < cutoff), "Unavailable source")
        contents[role] = dict(period=p, publication=stamp, sources=sources, comparative_date=comparison)
    evidence = {k: {label: v for label, v in part.items() if label != "token"} for k, part in parts.items()}
    return dict(code=row["code"], exchange_code=row["exchange_code"], cutoff=cutoff, history=row["history"],
                status=row["status"], cautions=row["cautions"], strong_columns=row["strong_columns"],
                provider=contents, public=evidence, input_changes=0, strategy_input_approved=False,
                holdout_locked=True, outcomes_examined=False)


def summary(packet):
    counts = Counter(r["status"] for r in packet["records"])
    documents = [r for r in packet["records"] if r["documentary_sum"]]
    paths = set()
    terms, monthly, strong = Counter(), Counter(), Counter()
    for item in documents:
        monthly[item["cutoff"]] += 1
        if item["strong_columns"]:
            strong[item["status"]] += 1
        for spec in packet["references"][item["evidence"]][1].values():
            paths.update(t["path"] for t in spec["citations"])
            terms[spec["source"]] += 1
    return dict(proof=pin(packet), cases=sum(counts.values()), categories=counts, terms=terms,
                distinct_documents=len(paths), documented=len(documents), compact=len(packet["references"]),
                strong_columns=strong, minimum=min(monthly.values()), maximum=max(monthly.values()),
                issuers=len({r["code"] for r in documents}), dates=len({r["cutoff"] for r in documents}),
                input_changes=0, strategy_input_approved=False, holdout_locked=True, outcomes_examined=False)


def report(base, *, save=False, symbol=None, cutoff=None):
    folder = base / AREA
    require((symbol is None) == (cutoff is None), "Specify a symbol and cutoff together")
    if symbol is not None:
        require(not save, "A single observation is read-only")
        return explain(load(folder / "repairs", REGISTER), load(folder / "stream", STREAM), symbol, cutoff)
    packet = assemble(base)
    result = summary(packet)
    require(result["proof"] == REGISTER, "Different dated repair references")
    if save:
        persist(folder / "repairs", packet)
    return result


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    cli.add_argument("--symbol")
    cli.add_argument("--cutoff")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
