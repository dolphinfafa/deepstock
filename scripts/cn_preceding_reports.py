"""Dated report selection and offline reuse for the preceding side of every fiscal advance."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path

from deepstock.data.store import write_json
from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_advanced_documents import observation, validate_manifest
from scripts.capture_cn_advanced_identity import locations
from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.capture_cn_preceding_documents import HELD, INVENTORY
from scripts.cn_advanced_identity import previous
from scripts.cn_preceding_directory import AREA, EARLIER, REGISTER, inventory, pin, require
from scripts.cn_public_reports import resolve
from scripts.cn_release_stream import roles
from scripts.report_cn_advanced_evidence import COMBINED, DOCS, LOCKS, load
from scripts.report_cn_advanced_periods import relative, releases

DATES = "de9039265e52f59041e08df3607cce798ffb7956d5f06426a20cd923ca4fa04d"
RETAINED = "ec725af57ceba6ef2ad6f3a56c12ff1830f239a2e86c982f678c1c4d21d789f9"


def all_dates(rows, versions, terms, papers):
    published, scripts = releases(terms, papers)
    by_date, titles = defaultdict(dict), {}
    flags, equal = Counter(), Counter()
    for (code, p, stamp, token), uses in sorted(terms.items()):
        series = published.get((code, p), [])
        for cut, role, original in uses:
            state, visible = relative(series, stamp, cut)
            flags[state] += 1
            equal[role] += int(any(r[0] == cut for r in series))
            require(original.startswith(code + ".") and role not in by_date[original, cut], "Repeated preceding role")
            by_date[original, cut][role] = [p, stamp, token, state, [r[1] for r in visible]]
            for d, path, status, size in visible:
                ref = [code, p, d, status, size]
                require(titles.setdefault(path, ref) == ref and d < cut, "Changed dated title")
    cases, groups = [], Counter()
    for issuer, cut, label, ref in rows:
        active = by_date.pop((issuer, cut), {})
        earlier = versions[ref][1]["1"]
        expected = {k: [p, d, t] for k, p, d, t, *_ in earlier}
        require({k: v[0] for k, v in expected.items()} == roles(earlier[0][1]), "Incomplete older state")
        for k, (p, d, token) in expected.items():
            if d is None or p < "20100101":
                require(k not in active, "Out-of-range term assigned new evidence")
                active[k] = [p, d, token, "missing_value" if d is None else "outside", []]
        require({k: v[:3] for k, v in active.items()} == expected, "Different publication inputs")
        tags = {v[3] for v in active.values()}
        scope = ("missing_value" if "missing_value" in tags else "outside" if "outside" in tags else
                 "all_sole" if tags == {"sole"} else "no_exact"
                 if tags & {"absent", "before", "after", "between"} else "versions")
        groups[scope] += 1
        cases.append([issuer, cut, label, ref, scope, active])
    require(not by_date, "Unresolved preceding cases")
    return dict(records=cases, titles=titles, groups=groups, tags=Counter(t[3] for t in titles.values()),
                metadata=scripts, states=flags, at_cutoff=equal, **LOCKS)


def ownership(base, titles):
    linked = json.loads((base / DOCS / "sources.json").read_bytes())
    require(pin(linked) == COMBINED, "Wrong new-side reports")
    held = previous(base)
    roots = locations(base, "server")
    other = [p.parent for p in sorted(base.glob("cn-*/pdf")) if p.parent not in roots]
    files = {k: {} for k in ("shared", "server", "previous", "additional")}
    verified = {}
    for path, (code, period, day, label, size) in sorted(titles.items()):
        if path in linked:
            require(titles[path] == linked[path], "One document assigned to different dates or issuers")
            group = "shared"
        elif local := resolve(path, roots):
            group = "server"
            verified[path] = observation(*local)
            require(path not in held or held[path][0] == verified[path][0], "Conflicting retained bytes")
        elif path in held:
            group = "previous"
            verified[path] = held[path]
        else:
            require(not resolve(path, other), "Another retained local archive")
            group = "additional"
        files[group][path] = [period, code, size]
    return files, verified


def prepare(base, *, save=False):
    rows, terms, papers, _ = inventory(base)
    stream = load(base / AREA / "stream", REGISTER)
    dates = all_dates(rows, stream["versions"], terms, papers)
    require(pin(dates) == DATES, "Changed preceding dated reports")
    files, proofs = ownership(base, dates["titles"])
    require(pin(proofs) == RETAINED, "Changed retained receipts")
    for group in HELD:
        require(pin({p: proofs[p] for p in files[group]}) == HELD[group], "Changed original host")
    for group, schedule in files.items():
        validate_manifest(schedule, INVENTORY[group])
    if save:
        root = base / EARLIER
        require(persist(root / "dates", dates) == DATES, "Different dated register")
        for group, schedule in files.items():
            name = root / (group + ".json")
            if not name.exists():
                write_json(name, schedule)
            require(json.loads(name.read_bytes()) == schedule, "Changed preceding files")
    return dict(dates=DATES, retained=RETAINED, groups=dates["groups"], titles=dates["tags"], states=dates["states"],
                paths={k: len(v) for k, v in files.items()}, **LOCKS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(prepare(**vars(cli.parse_args())), sort_keys=True))
