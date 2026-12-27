"""Find strictly earlier issuer covers for non-shared preceding statements without consulting amounts."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import httpx

from deepstock.data.store import write_json
from deepstock.strategies.cn.auction.forward import _command_lock
from scripts.capture_cn_advanced_documents import observation, refusal, validate_manifest
from scripts.capture_cn_advanced_identity import COVERS
from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.capture_cn_preceding_documents import EARLIER
from scripts.capture_cn_preceding_covers import HELD, INVENTORY, NAMES, locations
from scripts.cn_advanced_directory import IDENTITIES, discover, ordinal, population
from scripts.cn_advanced_identity import ORIGINS, fill, fixed as old_directory, previous, schedule, target_days
from scripts.cn_preceding_fields import READINGS, sources
from scripts.cn_prior_fields import company
from scripts.cn_prior_sample import open_register
from scripts.cn_public_reports import pin, resolve
from scripts.report_cn_statement_evidence import require
from scripts.report_cn_advanced_names import read_covers

RETAINED = "ed7e08236f2047db203e5e3d178e4be07cb220e408d0ef87f131436243f3c314"
COUNTS = [449, 423, 211, 191194, 441, 397, 2616, 159, 50083]
SOURCES = [
    "5ec41a77ed21d5c37da967a7b941ffa006e868146b6d0a98a4275623df975b14",
    "3973a1df628ae59f9c0884f4099cb5891144017f029a49230d8b9076242b0b11",
    "1b8a082ab4caa753c3f55f9e5254433fe0cf85444b60739fabbc3c19a6924e25",
    "7a9fe9b2521f84161c0e5b265a9707e305c8a3f9c373b5a152bc4e923a313b55",
    "519413eccf3e80798a2d3cf3344561e5f964cfe5367d53ad288b3222ac595131",
    "8a61d9e31f6e9e0d8ec3c7489e10f0c3832d95f7ff4fb1ff29459a4a3d297d3b",
]


DIRECTORY = [
    "fd68f0aa19e1b98f7da70e5da370d1f4e1c41d9c8fcce92e1f9ea1e8f3d238a0",
    "3de95b5dfa21d8ca6c355c83c7e713a412a8e9263656770571be58ed4a775815",
    "3b2e910e199072038bbb0255cdbbb0b3a7aac577ba37f34f4b0f9d4550a346c3",
    "a725cacad7883515b35c2e82e54caf5c0c30d37c588d9399c391d5c1dbdd8b41",
]


def subjects(base):
    dated, records, _ = sources(base)
    _, roll = population(base)
    known, _ = discover(base, roll)
    require(pin(known) == IDENTITIES and len(known) == len(set(known.values())) == 504, "Changed issuer set")
    people = {}
    for p, record in sorted(records.items()):
        if record["status"] != "name_only":
            continue
        issuer, period, stamp, label, _ = dated["titles"][p]
        pair = [record[k]["identity"] for k in ("pdfium", "pypdf")]
        require(company(*pair) == ("name_only", record["name"]) and record["complete"]
                and (issuer, period) == (record["code"], record["period"]), "Different named subject")
        people[p] = dict(code=issuer, period=period, day=stamp, name=record["name"], title=label,
                         organization=known[issuer])
    return people


def plan(base):
    people = subjects(base)
    active = {p: v for p, v in people.items() if v["title"] == "unmarked"}
    days, orgs = target_days(active)
    origins = (*ORIGINS, COVERS, EARLIER)
    found, pages, spans, gaps = schedule(base, active, origins=origins)
    evidence = [pin(t) for t in (people, active, found, pages, spans, gaps)]
    counts = [len(people), len(active), len(orgs), sum(map(len, days.values())), len(pages),
              len(spans), sum(map(len, found.values())), len(gaps), sum(ordinal(b) - ordinal(a) + 1 for _, a, b in gaps)]
    return people, active, found, gaps, days, orgs, counts, evidence


def directory(base, client=None, *, progress=False):
    people, active, found, gaps, days, orgs, counts, evidence = plan(base)
    require(counts == COUNTS and evidence == SOURCES, "Different preceding identity request")
    data = fill(base / NAMES, people, active, found, gaps, days, orgs, client, progress=progress)
    _, mapped, candidates, receipts, found = data
    require(len(receipts) == 159 and sum(map(len, found.values())) == 3230 and len(candidates) == 1499
            and [pin(v) for v in (receipts, found, mapped, candidates)] == DIRECTORY,
            "Different cover directories or prior selection")
    return data


def request_directory(base, *, fetch=False, progress=False):
    root = base / NAMES
    if not fetch:
        return directory(base, progress=progress)
    root.mkdir(exist_ok=True, parents=True)
    with _command_lock(root, "directory") as acquired:
        require(acquired, "Parallel directory request")
        hooks = {"response": [lambda response: refusal(root, response)]}
        with httpx.Client(follow_redirects=False, event_hooks=hooks) as client:
            return directory(base, client, progress=progress)


def existing(base):
    _, _, selected = old_directory(base)
    covers = read_covers(base, selected)
    known = previous(base)
    for scope in ("previous", "additional"):
        key, proof = READINGS[scope]
        rows = open_register(base / EARLIER / "readings", key)["ledger"]
        require(pin(rows) == proof, "Different preceding receipts")
        for p, entry in rows.items():
            require(known.setdefault(p, entry) == entry, "Several original observations")
    return known, selected, covers


def locate(base, candidates, roots):
    prior, selected, covers = existing(base)
    rest = [d.parent for d in sorted(base.glob("cn-*/pdf")) if d.parent not in roots]
    inventory = {k: {} for k in ("shared", "server", "previous", "additional", "unheld")}
    verified = {}
    for p, item in sorted(candidates.items()):
        if p in covers:
            require(selected[p] == item, "Changed prior cover description")
            key = "shared"
        elif file := resolve(p, roots):
            key = "server"
            verified[p] = observation(*file)
            require(p not in prior or prior[p][0] == verified[p][0], "Inconsistent original evidence")
        elif p in prior:
            key = "previous"
            verified[p] = prior[p]
        else:
            require(not resolve(p, rest), "Unaccounted server receipt")
            key = "additional" if item["role"] == "summary" else "unheld"
        inventory[key][p] = [item["period"], item["code"], item["kb"]]
    return inventory, verified


def prepare(base, *, fetch=False, save=False, progress=False):
    people, mapped, candidates, _, _ = request_directory(base, fetch=fetch, progress=progress)
    groups, verified = locate(base, candidates, locations(base, "server"))
    require(pin(verified) == RETAINED and all(pin({p: verified[p] for p in groups[k]}) == proof
            for k, proof in HELD.items()), "Changed retained cover evidence")
    root = base / NAMES
    for key, rows in groups.items():
        validate_manifest(rows, INVENTORY[key], earliest="20091231")
        path = root / (key + ".json")
        if save and not path.exists():
            write_json(path, rows)
        if save or path.exists():
            require(json.loads(path.read_bytes()) == rows, "Different cover descriptions")
    return dict(subjects=len(people), active=len(mapped), candidates=len(candidates), directory=DIRECTORY,
                files={k: len(v) for k, v in groups.items()}, retained=RETAINED,
                holdout_locked=True, strategy_input_approved=False, outcomes_examined=False)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    cli.add_argument("--fetch", action="store_true")
    cli.add_argument("--progress", action="store_true")
    print(json.dumps(prepare(**vars(cli.parse_args())), sort_keys=True))
