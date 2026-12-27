"""Check all pre-adjustment labels independently of the current comparison and of any licensed data."""
from __future__ import annotations

from collections import Counter

from scripts.cn_comparative_fields import (
    EXPLICIT, READERS, ROOT, expanded, open_register, pin, require,
)
from scripts.cn_release_stream import DIGEST
from scripts.report_cn_advanced_evidence import LOCKS


def examine(original, paper):
    require(paper["source_record"] == pin(original) and paper["complete"] == original["complete"],
            "Different document in the before-column check")
    positions, common = {}, []
    for engine in READERS:
        positions[engine] = []
        for cell in original[engine]["cells"]:
            if original["period"].endswith("1231"):
                require(len(cell) == 4 and cell[2] not in EXPLICIT, "Unexpected explicit interim on annual")
                continue
            require(len(cell) == 6 and (cell[2] in EXPLICIT) == bool(cell[5]), "Different before and after labels")
            if cell[2] in EXPLICIT:
                require(all(isinstance(d, str) and DIGEST.fullmatch(d) for d in cell[3:]),
                        "Incomplete pre-adjustment row")
                positions[engine].append(cell)
    if paper["complete"]:
        left, right = [{tuple(cell[:1] + cell[2:]) for cell in positions[k]} for k in READERS]
        common = sorted(left & right)
    require(common == sorted(tuple(v) for v in original["common"] if v[1] in EXPLICIT),
            "Changed three-column agreement")
    any_seen = any(positions.values())
    if not any_seen:
        require(all(not paper[k]["before"] for k in ("combined", "native")), "Invented before amount")
        return None
    seen = {r[5] for cells in positions.values() for r in cells}
    signed = paper["combined"]["before"]
    state = ("competing" if len(seen) > 1 else "incomplete" if not paper["complete"]
             else "one_reader" if not all(positions.values()) else "different_positions" if not common
             else "not_unique" if not signed else "shared")
    if state == "shared":
        require(seen == {signed} and signed == paper["native"]["before"]
                and all(v[2:] == tuple(paper["combined"][k] for k in ("current", "compared", "before")) for v in common),
                "Unverified signed column role")
    if state == "competing":
        require("competing_values" in paper["warnings"], "Dropped an alternative before amount")
    return dict(state=state, readers=[len(positions[k]) for k in READERS], common=len(common),
                positions=pin(positions), amounts=pin(sorted(seen)))


def inspect(base, fields):
    records = {}
    visited = set()
    for key, _ in fields["sources"].values():
        for path, source in expanded(open_register(base / ROOT / "readings", key)).items():
            require(path not in visited, "Overlapping source data")
            visited.add(path)
            item = examine(source, fields["records"][path])
            if item:
                records[path] = item
    require(visited == fields["records"].keys() and not fields["provider_values_used"], "Missing original checks")
    return dict(records=records, examined=len(visited), fields=pin(fields), provider_values_used=False, **LOCKS)


def summarize(result):
    return dict(examined=result["examined"], seen=len(result["records"]),
                status=Counter(x["state"] for x in result["records"].values()))
