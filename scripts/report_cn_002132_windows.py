"""Check original 002132 Q3 amounts and the effective version for each development cutoff."""
from __future__ import annotations

import argparse
from datetime import date
import gzip
import json
from pathlib import Path

from deepstock.data.store import digest
from scripts.cn_002132_publication import (
    DAYS, FOLDER, ISSUER, NEW, OLD, OVERLAP, PERIOD, Q, READERS, SAFETY, SHORT, amount, cached, condensed, norm,
    notice, persist, pin, require, resolve, statement,
)
from scripts.cn_listing_directory import API, publication
from scripts.report_cn_development_evidence import INCOME, TARGET
from scripts.report_cn_other_readings import DEFAULT
from scripts.report_cn_primary_positions import AREA, AUDIT, DESTINATION, READING, load, stores

EARLIER = "0ba7034f1ec6390caed52a80f0795ecb965240ec67fde8d5f8ad9a5fa5bdd3c1"
RECEIPT = "c0c17b15997c330af70ac0af151d7a6efb63fb3bf53692916905bf73c06af285"
FOUR = "e1bf1aa5646fa8fbe3cd4575472ab6ef02f2b15624b1beb8c0476eb68ae8d36c"
LETTER_PROOF = "2694ef47da76c1d4836b5bdb4c7bc6914d7a7365e99d507364e0a8ff639cb023"
COVER = "finalpage/2014-10-28/1200342142.PDF"
STAGES = ["cancelled", "revised"]
PROOF = "22e2c088128cf4436a1486785f3210e470b11f664d6f7549d150c48080f24d0f"
WINDOWS = "ae63cff70d84049bf1fd3d06f1d38ee8690b79f8ebc6741101c5df28354cd482"


def earlier(base):
    root = base / "cn-component-evidence-20261226" / "directory"
    file = root / (EARLIER + ".json.gz")
    record = json.loads(file.with_suffix("").read_bytes())
    require(pin(record) == RECEIPT and record["url"] == API and record["http"] == 200
            and record["params"]["stock"] == ",".join(Q[:2]) and digest(file) == record["sha256"],
            "Unverified periodic archive")
    value = json.loads(gzip.decompress(file.read_bytes()))
    rows = [publication(z, *Q[:2], "20130401", "20150331") for z in value["announcements"]]
    hits = sorted(z[:5] for z in rows if "2014\u5e74\u7b2c\u4e09\u5b63\u5ea6\u62a5\u544a" in z[2])
    require(len(rows) == value["totalAnnouncement"] == 18 and len(hits) == 4
            and {r[1] for r in hits} == {OLD, COVER, NEW, SHORT} and pin(hits) == FOUR
            and pin([r for r in hits if r[1] in (NEW, SHORT)]) == OVERLAP,
            "Other version, missing original or changed dates")
    return [RECEIPT, FOUR, OVERLAP]


def issued(pages, stem, index):
    require(index in (0, 1) and stem == Path((OLD, NEW)[index]).stem
            and ISSUER + "2014\u5e74\u7b2c\u4e09\u5b63\u5ea6\u62a5\u544a" in norm(pages[0]), "Unexpected full report")
    quarter, ytd = condensed(pages[2])
    current, prior = statement(pages[16], pages[17+index], stem)
    require(amount(ytd) == current, "Full report summary disagrees with its consolidated table")
    return [amount(quarter), current, prior]


def reference(base, record):
    original = load(base / AREA / "readings", READING)
    updated = load(base / DESTINATION / "positions", AUDIT)
    roots = stores(base)
    native = base.parent / "takeover-20261224" / "filing-readers30"
    results = []
    for i, path in enumerate((OLD, NEW)):
        meta = original["docs"][path]
        file, sha = resolve(path, roots)
        require(meta["source"] == sha and (meta["code"], meta["period"], meta["day"], meta["title"])
                == (Q[0], PERIOD, DAYS[i], STAGES[i]), "Unexpected full report release")
        choices = sorted(native.glob("*/" + sha + ".json.gz"))
        require(choices, "Earlier reading unavailable")
        reading, proof = cached(file, sha, choices[0].parent)
        require(proof == original["general"][path]["text"] and not any(reading["issues"].values()),
                "Different text on replay")
        values = [issued(reading["pages"][r], file.stem, i) for r in READERS]
        previous = updated["cells"][NEW]["token"] if i else meta["value"]
        require(values[0] == values[1] == record["values"][i] and previous == values[0][1],
                "Notice and full reports do not reconcile")
        results.append(dict(source=sha, reading=proof, summary=3, statement=[17, 18+i],
                            publication=DAYS[i], version=STAGES[i], token=previous))
    return results


def vintage(cutoff):
    day = date.fromisoformat(cutoff)
    require(day.strftime("%Y%m%d") == cutoff, "Expected a compact civil day")
    choices = [i for i, d in enumerate(DAYS) if d < cutoff]
    return choices[-1] if choices else None


def windows(timeline, reports):
    require([r["publication"] for r in reports] == list(DAYS)
            and reports[0]["token"] != reports[1]["token"], "Wrong versions")
    rows = []
    for cutoff, terms in timeline:
        matches = [term for term in terms if term[1] == PERIOD]
        require(len(matches) <= 1, "Repeated fiscal term on one date")
        for role, _, stamp, token, *_ in matches:
            ix = vintage(cutoff)
            require(ix is not None and role in {"current", "interim"}, "Undisclosed or unrelated role")
            item = reports[ix]
            checks = [token == item["token"], stamp < cutoff, stamp == item["publication"]]
            require(all(checks), "Incorrect effective period or version")
            rows.append([cutoff, role, stamp, ix, *checks])
    return rows


def audit(base):
    directory = earlier(base)
    letter = load(base / FOLDER / "notice", LETTER_PROOF)
    require(letter["host"] == "quantitative" and letter["publication"] == list(DAYS)
            and letter["inventory"][-1] == OVERLAP, "Missing signed receipt")
    reports = reference(base, letter)
    income = load(base / TARGET / "income", INCOME)
    trail = [(cut, income["states"][idx][1][1]["joined"]) for c, cut, idx in income["records"] if c == "002132.SZ"]
    require(len(trail) == len({r[0] for r in trail}) == 108 and trail == sorted(trail),
            "Incomplete development timeline")
    rows = windows(trail, reports)
    require(len(rows) == 12 and pin(rows) == WINDOWS, "Additional or missing 002132 use")
    return dict(host="server", inventory=directory, sources=[READING, AUDIT, INCOME, LETTER_PROOF], reports=reports,
                original=sum(r[3] == 0 for r in rows), revised=sum(r[3] == 1 for r in rows),
                interim=sum(r[1] == "interim" for r in rows), checked=len(trail), uses=rows, **SAFETY)


def report(host, base=DEFAULT, *, save=False):
    require(host in ("server", "quantitative"), "Unrecognized archive")
    if host == "quantitative":
        packet = notice(base, save=save)
        require(pin(packet) == LETTER_PROOF, "Revised notice receipt")
        return dict(proof=pin(packet), dates=packet["publication"], increased=packet["ytd_increased"], **SAFETY)
    packet = audit(base)
    require(pin(packet) == PROOF, "Unexpected 002132 evidence")
    if save:
        persist(base / FOLDER / "cutoffs", packet)
    return dict(proof=pin(packet), **{k: packet[k] for k in ("checked", "original", "revised", "interim")}, **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("host", choices=["server", "quantitative"])
    cli.add_argument("--base", type=Path, default=DEFAULT)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
