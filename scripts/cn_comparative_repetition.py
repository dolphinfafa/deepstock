"""Check identical annual and interim positions on the same exchange code without reading provider amounts."""
from __future__ import annotations

from collections import defaultdict

from scripts.cn_comparative_fields import (
    DATES, INVENTORY, LEVELS, ROOT, amounts, cells, clean, expanded, open_register, pin, require,
)
from scripts.cn_release_stream import amount
from scripts.report_cn_advanced_evidence import LOCKS


KINDS = ("current", "compared", "before")
ZERO = amount(0)


def common_rows(base, evidence):
    rows = {}
    for key, _ in evidence["sources"].values():
        data = expanded(open_register(base / ROOT / "readings", key))
        for path, original in data.items():
            row = evidence["records"][path]
            shared = cells(original, include_layout=True)
            require(path not in rows and row["source_record"] == pin(original)
                    and row["combined"] == amounts(shared) and row["locations"] == [v[:3] for v in shared]
                    and row["native"] == amounts([v for v in shared if v[0] == "native"]),
                    "Different signed source or position")
            rows[path] = shared
    require(rows.keys() == evidence["records"].keys(), "Missing filing fields")
    return rows


def compare(rows, shared):
    """Retain every independent location, across all versions, including unverified and conflicting amounts."""
    require(rows.keys() == shared.keys(), "Changed source keys")
    years = defaultdict(list)
    for path, paper in sorted(rows.items()):
        require(not shared[path] or amounts(shared[path]) == paper["combined"], "Different common locations")
        require(shared[path] == [] or paper["complete"], "Incomplete comparison")
        period = paper["period"]
        if period.endswith("1231"):
            for i, cell in enumerate(shared[path]):
                require(not cell[4] and not cell[5], "Interim columns on an annual observation")
                years[paper["code"], period, cell[3]].append((path, i))
    found = {}
    for path, paper in sorted(rows.items()):
        if paper["period"].endswith("1231"):
            continue
        previous = str(int(paper["period"][:4]) - 1) + "1231"
        results = []
        for i, cell in enumerate(shared[path]):
            for kind, token in zip(KINDS, cell[3:], strict=True):
                if token is None:
                    continue
                for annual, j in years.get((paper["code"], previous, token), ()):
                    other = rows[annual]
                    order = ("prior" if other["stamp"] < paper["stamp"] else
                             "same" if other["stamp"] == paper["stamp"] else "later")
                    match = bool(paper["legal"] and paper["legal"] == other["legal"])
                    eligible = []
                    for level in LEVELS:
                        view = "native" if level == "native" else "combined"
                        if level == "native" and (cell[0] != "native" or shared[annual][j][0] != "native"):
                            continue
                        if match and clean(paper, level) and clean(other, level):
                            require(paper[view][kind] == token == other[view]["current"],
                                    "Unverified single amount behind repeated position")
                            eligible.append(level)
                    results.append(dict(kind=kind, interim_position=i, annual=annual, annual_position=j,
                                        order=order, same_name=match, zero=token == ZERO, levels=eligible))
        if results:
            found[path] = results
    return found


def summarize(found):
    buckets = defaultdict(set)
    for path, results in found.items():
        for entry in results:
            prefix = "/".join((entry["kind"], entry["order"], "zero" if entry["zero"] else "nonzero"))
            for label in ["any", *entry["levels"]]:
                buckets[prefix + "/" + label].add(path)
    return dict(interim=len(found), annual=len({r["annual"] for records in found.values() for r in records}),
                observations=sum(map(len, found.values())), documents={k: len(v) for k, v in sorted(buckets.items())})


def inspect(base, evidence, *, complete=True):
    require(not evidence["provider_values_used"] and evidence["titles"] == DATES
            and evidence["sources"].keys() == evidence["positions"].keys()
            and (not complete or evidence["sources"].keys() == INVENTORY.keys()), "Different document population")
    shared = common_rows(base, evidence)
    records = compare(evidence["records"], shared)
    return dict(records=records, fields=pin(evidence), positions=pin(shared), examined=len(shared),
                provider_values_used=False, **LOCKS)
