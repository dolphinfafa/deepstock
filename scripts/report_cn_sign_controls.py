"""Compare each open monthly sign with the new independent, dated readings. Keep conditional evidence separate."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

from scripts.report_cn_secondary_amounts import page_evidence, save_ocr
from scripts.report_cn_sign_files import COLUMNS, DIGEST, FOLDER, ORIGINALS, SAFETY, directory_symbol, persist, pin, require
from scripts.report_cn_sign_readings import DEFAULT, SAMPLE, load, obtain

HOSTS = {
    "server": "5db9dce254e87a1f7b5e8353d90b097cfd1a31f8bd783d4bdb641d30d6e87b9f",
    "quantitative": "ac3cba680a78d793fac2bdbe650c7a2b114c6d1311a59e6857c32fb2b5d44e95",
}
REVISIONS = "f4aa705e3ddaf602752b2be50b0c8245e46566fa35ab1ac8f4c622a0803199fb"
SCAN = "finalpage/2018-10-29/1205545626.PDF"


def originals(base, requested):
    docs = {}
    for host, key in HOSTS.items():
        request = obtain(base, host)
        data = load(base / FOLDER / "readings", key)
        require(data["selection"] == SAMPLE and data["host"] == host and data["request"] == pin(request)
                and data["records"].keys() == request["files"].keys() and pin(request["files"]) == ORIGINALS[host]
                and not docs.keys() & data["records"].keys(), "Different or duplicate source")
        for path, row in data["records"].items():
            require(requested[path] == request["files"][path] and requested[path][3] == row["source"]
                    and all(DIGEST.fullmatch(row[k]) for k in ("text", "positions", "scope", "extraction")),
                    "Public document or two-reader receipt changed")
            docs[path] = row
    require(docs.keys() == requested.keys(), "Missing reading host")
    return docs


def scan(base, sample, docs):
    """Two archived OCR profiles and two matching positions. Neither can count as native testimony."""
    require(sample["documents"][SCAN][:3] == ["002228", "20180930", "20181029"]
            and docs[SCAN]["pages"] == 32 and docs[SCAN]["scheduled"] == [] and not docs[SCAN]["native"],
            "Unrelated scan")
    recs = [(row, name, field) for row in sample["records"] for name, field in row["positions"].items()
            if SCAN in field.get("originals", ())]
    want = {r["amount"] for _, _, r in recs}
    require(len(want) == 1 and len(recs) == 6 and all(k == "interim" and r["originals"] == [SCAN]
            for _, k, r in recs), "Different source field")
    profiles = [pin(save_ocr(base, sparse=v)) for v in (False, True)]
    evidence = page_evidence(base, Path(SCAN).stem, want)
    checks = {}
    for key, expected in (("ocr", [12, 24]), ("sparse", [24, 48])):
        rows = evidence[key]
        require([r["page"] for r in rows] == [3, 25] and [r["line"] for r in rows] == expected
                and all(not r["flags"] and r["pieces"] == 1 and r["token"] in want for r in rows),
                "Unexpected sign, field or OCR location")
        checks[key] = [[r["page"], r["line"], pin(r["boxes"])] for r in rows]
    return dict(source=docs[SCAN]["source"], pages=docs[SCAN]["pages"], occurrences=len(recs),
                profiles=profiles, evidence=checks, proof=pin(evidence), include=False)


def panel(docs):
    """Collect only direct evidence. No propagation through chains of unverified names."""
    known = {}
    for path, (code, day, doc) in docs.items():
        if doc["status"] == "direct":
            require(doc["name"] and DIGEST.fullmatch(doc["name"]), "Incomplete direct identity")
            known.setdefault(doc["name"], []).append([day, code, path])
    return known


def identify(doc, issuer, date, known):
    if doc["status"] != "name_only":
        return doc["status"], []
    visible = [p for day, code, p in known.get(doc["name"], []) if day < date and code == issuer]
    other = [p for day, code, p in known.get(doc["name"], []) if day <= date and code != issuer]
    if other:
        return "conflict", sorted(other)
    return ("earlier_name", sorted(visible)) if visible else ("name_only", [])


def tests(column, entry, doc, initial):
    """The alleged original in a three-column restatement must match the earlier publication."""
    native = 1 if column == "comparison" else 0
    values = {r[2+native] for r in doc["native"] if r[2+native]}
    before = {r[4] for r in doc["native"] if r[4]} if native else set()
    printed = doc["table"]
    pairs = list(printed["tables"].values())
    observed = {v["printed"][native] for v in pairs}
    aim = entry["amount"]
    flags = set()
    if any(doc["disputes"]) or printed["status"] == "different":
        flags.add("readers")
    if (values | observed) - {aim}:
        flags.add("disagreement")
    if before - {initial}:
        flags.add("earlier_mismatch")
    if any(v["issuer"] and v["issuer"] != doc["name"] for v in pairs):
        flags.add("preparer")
    if not pairs:
        flags.add("no_table")
    if any(v["mode"] == "cover" for v in pairs):
        flags.add("cover_only")
    existing = entry["earlier_test"]
    if isinstance(existing, list):
        flags.update(f for f in existing if f in ("scope", "signed_position", "before_unconfirmed", "before_different"))
    if entry["kind"] != ("4" if native else "1"):
        flags.add("other_report_type")
    return dict(native=aim in values, physical=aim in observed, before=bool(before), flags=sorted(flags))


def role(name, entry, row, sample, docs, known):
    paths = entry["originals"]
    fixed = dict(role=name, period=entry["period"], day=entry["date"], versions=entry["versions"],
                 prior=entry["earlier_test"], alternatives=len(entry["timeline"]))
    if len(paths) != 1:
        return dict(fixed, flags=["tie" if paths else "missing"])
    path, = paths
    code, period, stamp, digest = sample["documents"][path]
    doc = docs[path]
    require(stamp == entry["date"] < row["cutoff"] and path[10:20].replace("-", "") == stamp
            and directory_symbol(row["symbol"], stamp) == code and period == entry["period"]
            and doc["source"] == digest, "Wrong release matched to component")
    status, related = identify(doc, code, stamp, known)
    result = tests(name, entry, doc, row["positions"]["interim"]["amount"])
    if status != "direct":
        result["flags"].append("issuer_" + status)
    if entry["labels"] != ["unmarked"]:
        result["flags"].append("marked")
    if len(entry["timeline"]) != 1:
        result["flags"].append("versions")
    return dict(fixed, **result, identity=status, related=related, path=path, source=pin(doc), legal=doc["name"])


def compare(row, sample, docs, known):
    scope = row["scope"]
    require(scope in ("four", "linked"), "Unknown sign population")
    fields = {k: role(k, row["positions"][k], row, sample, docs, known) for k in COLUMNS
              if k != "annual" or scope == "four"}
    require(fields["current"].get("path") == fields["comparison"].get("path")
            and fields["current"]["day"] == fields["comparison"]["day"], "Separated comparison")
    names = {a["legal"] for a in fields.values() if a.get("legal")}
    vetoes = {flag for a in fields.values() for flag in a["flags"]}
    if len(names) > 1:
        vetoes.add("name_change")
    paired = all(a.get("physical") for a in fields.values())
    if not vetoes:
        require(paired and len(names) == 1, "Unsupported reading")
        status = "same_identity"
    elif vetoes == {"name_change"}:
        require(paired and len(names) > 1, "Incomplete comparison of names")
        status = "different_names"
    elif paired:
        status = "other_limit"
    else:
        status = "missing_reading"
    return dict(scope=scope, symbol=row["symbol"], cutoff=row["cutoff"], pair=row["pair"], history=pin(row),
                quoted_normal=row["quoted_normal"], fields=fields, checks=sorted(vetoes), result=status)


def population(records):
    counts = {}
    for key, n in (("four", 127), ("linked", 97)):
        selected = [r for r in records if r["scope"] == key]
        require(len(selected) == n, "Changed sign cohort")
        groups = {}
        for kind in sorted({r["result"] for r in selected}):
            rows = [r for r in selected if r["result"] == kind]
            groups[kind] = dict(months=len(rows), pairs=len({r["pair"] for r in rows}),
                                issuers=len({r["symbol"] for r in rows}), normal=sum(r["quoted_normal"] for r in rows))
        cells = [v for r in selected for v in r["fields"].values()]
        counts[key] = dict(groups=groups, flags=Counter(c for r in selected for c in r["checks"]),
                           fields=len(cells), unique=sum("path" in a for a in cells),
                           methods=Counter(("both" if a.get("physical") and a.get("native") else
                                            "physical" if a.get("physical") else "common" if a.get("native")
                                            else "neither") for a in cells),
                           direct_table=Counter(v["role"] for v in cells if not v["flags"]),
                           dated=Counter(v["identity"] for v in cells if "identity" in v))
    return counts


def restatements(base, sample, docs):
    payload = load(base / FOLDER / "restatements", REVISIONS)
    require(payload["host"] == "quantitative" and payload["source"] == HOSTS["quantitative"]
            and len(payload["records"]) == 2, "Wrong additional summaries")
    results = {}
    for path, r in payload["records"].items():
        require(docs[path]["source"] == r["source"], "Wrong restatement input")
        rows = [a for a in sample["records"] if a["positions"]["current"]["originals"] == [path]]
        require(rows and len({a["pair"] for a in rows}) == 1, "Unknown dated comparison")
        compared = []
        for row in rows:
            positions = row["positions"]
            require(positions["comparison"]["originals"] == [path]
                    and positions["interim"]["date"] < positions["current"]["date"] < row["cutoff"],
                    "A later summary cannot serve as an earlier original")
            compared.append([positions[k]["amount"] == v for k, v in zip(
                ("current", "comparison", "interim"), r["monetary"], strict=True)])
        require(all(item == compared[0] for item in compared), "Unexpected change across monthly observations")
        results[path] = dict(first=rows[0]["cutoff"], last=rows[-1]["cutoff"], months=len(rows),
                             before_first=r["before_first"], reason=r["reason"], matched=compared[0],
                             scope=rows[0]["scope"], proof=pin(r))
    return results


def report(base, *, save=False):
    sample = load(base / FOLDER / "selection", SAMPLE)
    documents = sample["documents"]
    docs = originals(base, documents)
    known = panel({p: (code, stamp, docs[p]) for p, (code, _, stamp, _) in documents.items()})
    records = [compare(r, sample, docs, known) for r in sample["records"]]
    review = scan(base, sample, docs)
    summaries = restatements(base, sample, docs)
    result = dict(sources=[SAMPLE, *HOSTS.values(), REVISIONS], records=records, scan=review,
                  adjustments=summaries, summary=population(records), **SAFETY)
    if save:
        persist(base / FOLDER / "controls", result)
    return dict(proof=pin(result), **result["summary"], visual=pin(review), adjustments=summaries, **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
