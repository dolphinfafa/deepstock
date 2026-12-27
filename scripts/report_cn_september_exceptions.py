"""Reopen nine original statements to test an apparent revision, a duplicate and an allocation difference."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

from deepstock.data.store import digest
from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_advanced_documents import observation
from scripts.capture_cn_comparative_documents import DATES, DEFAULT, ROOT, locations, manifest
from scripts.cn_contemporary_covers import identify
from scripts.cn_prior_fields import company
from scripts.cn_prior_text import VERSIONS, cached
from scripts.cn_public_reports import resolve
from scripts.cn_september_checks import ISSUES, agreement, definitions, note, revision, sheet
from scripts.report_cn_advanced_evidence import LOCKS
from scripts.report_cn_dated_repairs import load, pin, require


CASES = {
    "finalpage/2013-10-31/63219359.PDF": ["600735", "20130930", "20131031", "unmarked", 417,
        "0b64338179d30a694ae4c460011090c01851452b60f1732c34105f3b63953c02"],
    "finalpage/2013-11-02/63228437.PDF": ["600735", "20130930", "20131102", "revised", 163,
        "f26fdbcf0ce7e3359cb76b80193609c147830ddff2af4eb8967d66ff1d855a22"],
    "finalpage/2014-10-29/1200346297.PDF": ["600739", "20140930", "20141029", "unmarked", 521,
        "e0c09a2954774db0ac4cde5b47885fb6661c683fceb1860e9f0603334cd0f191"],
    "finalpage/2015-04-30/1200946330.PDF": ["600795", "20150331", "20150430", "unmarked", 468,
        "0660cb0b29345ec64b53b47764f8e798d54085d1a1a82fc6976b20838b8f3d5d"],
    "finalpage/2015-08-25/1201486164.PDF": ["600795", "20150630", "20150825", "unmarked", 3239,
        "7005600427c1d5b51e8c3b82de75922a2bfdf838e26496b986e410f005c7fab6"],
    "finalpage/2015-10-31/1201744224.PDF": ["600795", "20150930", "20151031", "unmarked", 504,
        "b0081b2136f3c78525071e9523a8a3e2ce8deae924e9b08cdd641f09abdf03bf"],
    "finalpage/2016-04-29/1202274444.PDF": ["600795", "20160331", "20160429", "unmarked", 466,
        "89a7a6a2c067f18890ccb2fff9b0406be6971f51a854b5d1a8ce4aa19dccb05d"],
    "finalpage/2016-08-30/1202643800.PDF": ["600795", "20160630", "20160830", "unmarked", 3027,
        "7cdeaa30ee5575c4bc797121d94628d78d0509671632d3e7357772dd6521776f"],
    "finalpage/2016-10-29/1202803538.PDF": ["600795", "20160930", "20161029", "unmarked", 511,
        "2b99540651efcfecd6a351d17c19ad67e8a1adae98565fb04e25382afdd61150"],
}
SUBJECTS = {"600735": "direct", "600739": "name_only", "600795": "direct"}
PROOF = "14073c22f591a656de23dc00f12b2b84e848a29c0333c35057059606a7abb2bb"


def title_check(base):
    labels = load(base / ROOT / "dates", DATES)["titles"]
    subset = {p: labels[p] for p in CASES}
    require(subset == {p: r[:5] for p, r in CASES.items()}, "Changed correction title, issuer or day")
    return dict(titles=DATES, proof=pin(subset), originals=len(subset), **LOCKS)


def audit(base, cache, folder, *, refresh=False):
    stores, schedule = locations(base, "additional"), manifest(base, "additional")
    records, original = {}, []
    for path, (code, period, stamp, tag, size, version) in CASES.items():
        source = resolve(path, stores)
        require(source and source[1] == version and schedule[path] == [period, code, size]
                and period < stamp == path[10:20].replace("-", ""), "Changed document reference")
        file = source[0]
        receipt = observation(file, version)
        item, key = cached(file, version, cache, refresh=refresh)
        pages = item["pages"]
        require(not any(item["issues"].values()) and item["readers"] == VERSIONS and item["source"] == version
                and set(pages) == {"pypdf", "pdfium"}, "Native evidence is incomplete")
        authority = [identify(v, code, period) for v in pages.values()]
        status, name = company(*authority)
        require(status == SUBJECTS[code] and name, "Changed or conflicting issuer evidence")
        first = 4 if period[4:] == "0630" or code == "600735" or period == "20160331" else 3
        summary, group, positions, raw = agreement(
            pages, period, name, file, folder, version, first, refresh=refresh)
        evidence = dict(period=period, code=code, released=stamp, title=tag, source=receipt, native=key,
                        identity=status, name=name, authority=pin(authority), positions=positions)
        if code == "600735":
            values, coordinates = sheet(raw)
            require(group == values["parent"][2:] == summary[:2] and len(summary) == 3,
                    "Unmatched or shifted parent profit")
            original.append(values)
            evidence.update(coordinates=coordinates, parent=pin(group), summary=pin(summary))
        elif code == "600739":
            require(summary[1] == summary[2] and group == summary[:2], "Different explicit before or parent")
            evidence.update(duplicate=True, direct=False, parent=pin(group))
        else:
            markers = [note(v) for v in pages.values()]
            evidence.update(notes=markers, definitions=definitions(period, group, summary))
        require(digest(file) == version, "Document changed during reading")
        records[path] = evidence
    require(list(records) == sorted(records) and [r["title"] for r in records.values() if r["code"] == "600735"]
            == ["unmarked", "revised"], "Out of release order")
    return dict(records=records, revision=revision(*original), manifest=pin(schedule), titles=DATES,
                sources=pin(CASES), notes=pin(ISSUES), versions=VERSIONS, provider_values_used=False,
                returns_examined=False, **LOCKS)


def summarize(records):
    entries = {r["period"]: r["definitions"] for r in records.values() if "definitions" in r}
    require(len(entries) == 6 and sum(r.get("duplicate", False) for r in records.values()) == 1,
            "Wrong instrument review")
    methods = {k: ["same" if r[field]["same"] else "nominal" if r[field]["exact"] else "unexplained"
                   for field in ("current", "prior")] for k, r in entries.items()}
    repeated = {}
    for period, current in sorted(entries.items()):
        if current["prior"]["end"] in entries:
            prev = entries[current["prior"]["end"]]["current"]
            repeated[period] = {k: current["prior"][k] == prev[k] for k in ("summary", "printed", "difference")}
    return dict(reports=len(records), definitions=methods, repeated=repeated,
                counts=Counter(k for row in methods.values() for k in row))


def report(base, cache, folder, *, refresh=False, save=False):
    packet = audit(base, cache, folder, refresh=refresh)
    require(pin(packet) == PROOF, "Changed arithmetic, issue disclosures or positions")
    if save:
        require(persist(base / ROOT / "september-exceptions", packet) == PROOF, "Failed September replay")
    return dict(proof=PROOF, changed=packet["revision"]["changes"], **summarize(packet["records"]),
                provider_values_used=False, **LOCKS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--cache", type=Path, required=True)
    cli.add_argument("--folder", type=Path, required=True)
    cli.add_argument("--save", action="store_true")
    cli.add_argument("--refresh", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
