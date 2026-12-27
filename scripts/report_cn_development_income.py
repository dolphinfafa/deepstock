"""Build a deduplicated, dated income register for all C1 development observations. No prices or outcomes."""
from __future__ import annotations

import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import shutil

from scripts.cn_release_stream import DIGEST, SOURCES, roles, warning
from scripts.report_cn_component_grid import POPULATION, GRID, grid
from scripts.report_cn_release_stream import DEFAULT, DEVELOPMENT, REGISTER, measure, pin, persist, require
from scripts.report_cn_turnover_suspensions import SAFETY

TARGET = "cn-development-review-20261228"
RESERVE = 12 * 2**30 + 128 * 2**20


def verify_identity(code, cutoff, state):
    symbol, versions, amounts, alert = state
    require(code == symbol and versions.keys() == amounts.keys() == set(SOURCES)
            and alert == warning(versions["joined"]), "Changed source set or alert")
    for group, parts in versions.items():
        dates = {role: p for role, p, *_ in parts}
        require(len(dates) == len(parts) and (not parts or "current" in dates and dates == roles(dates["current"])),
                "Wrong fiscal role or duplicate component")
        for _, p, d, token, sources, other, comparison in parts:
            require((d is None and token is None and not sources or
                     d and p < d < cutoff and sources and set(sources) <= ({"1"} if group == "1" else {"1", "5"})
                     and (token in ("-", "?") or DIGEST.fullmatch(token)))
                    and (other is None and comparison is None or other and p < other < cutoff and comparison),
                    "Source or comparison outside its cutoff")
        available = bool(parts) and all(part[3] not in (None, "?", "-") for part in parts)
        require((amounts[group] is not None) == available and (not available or DIGEST.fullmatch(amounts[group])),
                "Trailing result without components")


def ordered(rows, versions, observed):
    """Preserve original calendar order and verify every source marker. Reject any orphan."""
    records, distinct = [], set()
    for code, cutoff, history, alert, *_ in rows:
        idx = observed.pop((code, cutoff), None)
        require(idx is not None and 0 <= idx < len(versions), "Missing or duplicate issuer-month")
        _, state = versions[idx]
        verify_identity(code, cutoff, state)
        old = state[2]["1"] is not None
        current = state[2]["joined"] is not None
        require(old == (history in ("original_complete", "advanced_period", "new_gap"))
                and current == (history not in ("absent", "still_incomplete", "new_gap"))
                and alert == {None: "none", "different": "difference", "ambiguous": "ambiguous"}[state[3]],
                "Different fiscal or comparison group")
        records.append([code, cutoff, idx])
        distinct.add(idx)
    require(not observed and distinct == set(range(len(versions))), "Orphaned development history")
    return records


def verify(packet):
    records, versions = packet["records"], packet["states"]
    require(packet["inputs"] == [DEVELOPMENT, REGISTER, GRID, POPULATION] and len(records) == 253720
            and len(versions) == 77486 and pin([r[:2] for r in records]) == POPULATION
            and len({x[0] for x in records}) == 2926 and len({x[1] for x in records}) == 108,
            "Different full development scope")
    require(len({s for s, _ in versions}) == len(versions) and all(pin(v) == s for s, v in versions),
            "Different component states")
    proof = sha256()
    for c, d, i in sorted(records):
        require(versions[i][1][0] == c, "Wrong issuer in state reference")
        proof.update(bytes.fromhex(pin([c, d, versions[i][0]])))
    require(proof.hexdigest() == packet["clock"], "Different dated version sequence")


def report(base=DEFAULT.parent, *, save=False, progress=False):
    require(shutil.disk_usage(base).free > RESERVE, "Insufficient space for evidence")
    labels, versions, reference = {}, [], {}

    def observe(code, cutoff, digest, identity):
        key = code, cutoff
        require(key not in labels, "Repeated dated observation")
        idx = reference.setdefault(digest, len(versions))
        if idx == len(versions):
            versions.append([digest, identity])
        require(versions[idx][1] == identity, "Conflicting state identity")
        labels[key] = idx

    result = measure(base, progress, observe=observe)
    require(pin(result) == REGISTER, "Release stream did not reproduce")
    if progress:
        print("independently verified SQL and publication order", len(labels), flush=True)
    records = ordered(grid(base)["entries"], versions, labels)
    packet = dict(inputs=[DEVELOPMENT, REGISTER, GRID, POPULATION], states=versions, records=records,
                  clock=result["history"], **SAFETY)
    verify(packet)
    if save:
        persist(base / TARGET / "income", packet)
    counts = Counter(k for _, _, i in records for k, v in versions[i][1][2].items() if v is not None)
    return dict(proof=pin(packet), months=len(records), states=len(versions), complete=counts, **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    cli.add_argument("--progress", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
