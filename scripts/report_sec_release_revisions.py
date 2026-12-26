"""Compare prior EPS at the original results announcement for the seven changed development pairs."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime
from decimal import Decimal
from hashlib import sha256
import json

from deepstock.data.store import DataStore, write_json
from scripts.capture_sec_periodic_pairs import OUTPUT, SOURCE, frozen, pin
from scripts.report_sec_eps_comparisons import RESULT, inspect as signed_pairs, printed
from scripts.report_sec_exhibit_eps import FOREIGN, PILOT, dollars, grid, scan
from scripts.report_sec_exhibit_history import clock, period_support
from scripts.report_sec_exhibit_pairs import IndependentTable
from scripts.report_sec_other_exhibits import INVENTORY, body, files, href_names
from scripts.report_sec_periodic_eps import CHECKS, KINDS
from scripts.report_sec_source_pilot import EVENTS, require, select
from scripts.sec_revision_headings import COMPARISONS, YTD_CHECK

INDICES = "4f27eab5165236eca1280eb2d9365207ca830f0a45a3c9b6da58a5a21a831d9a"
EVIDENCE = "e6e984aa844aad1f62d59979af1a5df3d5bb15ec9b3265f19d729bf2757cd4b7"


class Reader(IndependentTable):
    """Allow only the two percentage headers across two rows in the YTD control tables."""
    def __init__(self, cite):
        super().__init__(cite.table, empty_controls=True)
        self.ytd = cite.precision == "ytd"
        self.spacers = []

    def handle_starttag(self, tag, attrs):
        if self.depth == 1 and tag in ("td", "th"):
            props = dict(attrs)
            if props.get("rowspan", "1") != "1":
                require(self.ytd and len(self.rows) == 3 and props["rowspan"] == "2"
                        and props.get("colspan") == "3" and self.column_index in (15, 33),
                        "Unrecognized row span")
                self.spacers.append(self.column_index)
                attrs = [(k, v) for k, v in attrs if k != "rowspan"]
            if self.ytd and len(self.rows) == 4 and self.column_index in self.spacers:
                self.column_index += 3
        super().handle_starttag(tag, attrs)

    def finish(self, html):
        self.feed(html)
        self.close()
        require(self.valid() and self.spacers == ([15, 33] if self.ytd else []), "Invalid layout")
        if self.ytd:
            require([v for a, _, v in self.rows[3] if a in self.spacers] == ["% Better/ (Worse)"] * 2,
                    "Changed percent headings")
        return self.rows


def check_headers(rows, cite):
    require(len(rows) > cite.period_row + 1 and len(set(cite.periods)) == len(set(cite.dates)) == 2
            and cite.columns[0][1] <= cite.columns[1][0] and cite.dates[1] < cite.dates[0], "Overlapping columns")
    term, stamp = rows[cite.period_row:cite.period_row + 2]
    match = [(a, b) for a, b, v in term if v == cite.duration]
    require(len(match) == 1, "Missing or repeated duration")
    lower, upper = match[0]
    for (left, right), text in zip(cite.columns, cite.periods, strict=True):
        candidates = [(a, b) for a, b, v in stamp if lower <= a and b <= upper and v == text]
        require(candidates == [(left, right)], "Different fiscal heading")


def amount(row, column, *, inherited=False):
    left, right = column
    group = [(j, txt) for j, (a, b, txt) in enumerate(row) if txt and a < right and b > left]
    require(len(group) == 1 + (not inherited) and (inherited or group[0][1] == "$"), "Unclear currency or sign")
    j, token = group[-1]
    a, b, _ = row[j]
    value, second = dollars(row, j), printed(token)
    require(left <= a < b <= right and value is not None and second is not None
            and second.as_tuple() == Decimal(value).as_tuple(), "Signed readings disagree")
    return dict(index=j, position=[a, b], heading=[left, right], signed=value, currency="USD",
                precision=-second.as_tuple().exponent, inherited=inherited)


def layout(html, doc, cite):
    table = list(doc.iter("table"))[cite.table]
    first = grid(table)
    reader = Reader(cite)
    second = reader.finish(html)
    normalized = [[(a, b, v or "") for a, b, v in r] for r in first]
    require(first and normalized == second and not reader.collapsed_rows, "Independent layout changed")
    require(not FOREIGN.search(" ".join(v for row in second for _, _, v in row)), "Non-dollar heading")
    for rows in (first, second):
        check_headers(rows, cite)
    result = []
    for section in cite.sections:
        n = section.first_row
        for title in section.prefix:
            require([v for _, _, v in second[n] if v] == [title], "Different earnings basis")
            n += 1
        for kind, title in section.labels:
            require(second[n][0][0] == 0 and second[n][0][2] == title, "Different earnings label")
            inherited = cite.precision == "year" and kind == "diluted"
            if inherited:
                require(result[-1]["kind"] == "basic" and result[-1]["row"] == n - 1, "Missing dollar anchor")
            for role, col in zip(("current", "previous"), cite.columns, strict=True):
                require(all(v is not None or ((n, j) in reader.removed and a >= col[1])
                            for j, (a, _, v) in enumerate(first[n])), "Unconfirmed blank spacer")
                c = amount(normalized[n], col, inherited=inherited)
                require(c == amount(second[n], col, inherited=inherited), "Different signed positions")
                for r in (cite.period_row, cite.period_row + 1, n):
                    require(not any((r, j) in reader.removed and a < col[1]
                                    for j, (a, _, _) in enumerate(second[r])), "Shift in displayed column")
                result.append(dict(table=cite.table, basis=section.basis, row=n, role=role, kind=kind,
                                   heading_precision=cite.precision, **c))
            n += 1
    return dict(citation=pin(cite), layout=pin(second), empty=len(reader.removed), cells=result)


def compare(cells, eps):
    """Match both prior versions only after the positions and section titles are fixed."""
    result = []
    for cell in cells:
        refs = ["current"] if cell["role"] == "current" else ["prior", "copy"]
        kind = cell["kind"]
        require(all(eps[kind][key]["state"] == "unique" for key in refs), "Missing signed term")
        matches = [key for key in refs if Decimal(eps[kind][key]["signed"]) == Decimal(cell["signed"])]
        result.append(dict(cell, agrees=matches))
    return result


def verify(output, store, event, pair, row, original, eps, facts):
    from lxml import etree

    n, acc = pair["index"], event["accession"]
    cite = COMPARISONS[n]
    require(len(row["reports"]) == len(pair["candidates"]) == 1, "Changed attachment count or fiscal pair")
    report = row["reports"][0]
    current, previous = pair["current"], pair["candidates"][0]
    require(n == row["index"] == report["index"] == eps["index"] == original["index"]
            and acc == row["accession"] == report["accession"] and eps["all_single"]
            and int(event["cik"]) == int(row["cik"]) == int(current["cik"]) == int(previous["cik"])
            and current["form"] == previous["form"] == report["form"] == eps["form"] == cite.form
            and (current["period"], previous["period"]) == cite.dates and current["period"] == report["period"]
            and current["accepted"] == report["periodic_accepted"] and current["filed"] == report["filed"]
            and datetime.fromisoformat(report["accepted"]) == datetime.fromisoformat(event["acceptance_at"])
            and report["original"] and report["named_link"], "Changed fiscal pair")
    release = clock(report, pair, None)
    require(release["possible"] == original["possible"] and release["earlier_possible"], "Different time bounds")
    version, named = files(PILOT, acc)
    primary, _, ref = body(PILOT, event, event["primary_document"], version)
    name = report["source"]["exhibit"]
    require(ref == row["primary"] and name in href_names(primary) and list(named) == [name], "Broken exhibit link")
    raw, words, obs = body(PILOT, event, name, named[name])
    require(obs == report["source"] and sha256(raw.encode()).hexdigest() == report["html_sha256"]
            and sha256(words.encode()).hexdigest() == report["words_sha256"]
            and scan(raw)["cells"] == report["cells"], "Changed original release table")
    doc = etree.HTML(raw.encode(), parser=etree.HTMLParser(encoding="utf-8", no_network=True))
    readings = [layout(raw, doc, cite)]
    if n == 17:
        readings.append(layout(raw, doc, YTD_CHECK))
    proof = period_support(output, store, current, eps, facts,
                           {"current": current["period"], "copy": previous["period"]})
    proof.update(period_support(output, store, previous, eps, facts, {"prior": previous["period"]}))
    require(proof["prior"]["start"] == proof["copy"]["start"] and all(p["start"] for p in proof.values())
            and [proof[k]["digest"] for k in ("prior", "copy")] == original["documents"]
            and all(proof[k]["statement"] == original[k]["common"] and original[k]["common"]
                    for k in ("prior", "copy")), "Different original statements")
    cells = compare([cell for item in readings for cell in item["cells"]], eps)
    return dict(index=n, issuer=event["cik"], acceptance=report["accepted"], original=obs,
                accession=acc, later_acceptance=current["accepted"], earlier_acceptance=previous["accepted"],
                clock=release, cutoff=report["cutoff"], readings=readings, cells=cells,
                strict={k: report[k] for k in KINDS}, form=cite.form, period=proof,
                concepts={k: {field: eps[k][field]["signed"] for field in ("prior", "copy", "current")}
                          for k in KINDS})


def read(output=OUTPUT):
    packet = json.loads((output / "periodic-eps" / (CHECKS + ".json")).read_bytes())
    releases = json.loads((output / "other-exhibits" / (INVENTORY + ".json")).read_bytes())
    earlier = signed_pairs(output)
    events, pairs, store = select(SOURCE / EVENTS), frozen(), DataStore(output)
    require(pin(packet) == CHECKS and pin(releases) == INVENTORY and pin(earlier) == RESULT
            and releases["periodic"] == CHECKS and releases["holdout_locked"] and packet["holdout_locked"]
            and len(events) == len(pairs) == len(packet["events"]) == len(releases["events"]) == 200
            and pin([r["index"] for r in earlier]) == pin(list(COMPARISONS)) == INDICES,
            "Different comparisons or receipts")
    results = []
    for before in earlier:
        i = before["index"]
        results.append(verify(output, store, events[i], pairs[i], releases["events"][i],
                              before, packet["events"][i], packet["terms"]))
    return dict(events=results, changes=RESULT, periodic=CHECKS, inventory=INVENTORY, scope=INDICES,
                trials_run=0, strategy_input_approved=False, historical_delivery_verified=False, holdout_locked=True)


def outcome(cells, kind, role):
    seen = [r for r in cells if r["kind"] == kind and r["role"] == role and r["basis"] != "continuing_only"]
    if not seen:
        return "absent"
    if any(c["heading_precision"] == "ytd" for c in seen):
        return "ytd_only"
    if len(seen) > 1:
        return "several_bases" if len({r["basis"] for r in seen}) > 1 else "repeated"
    match = seen[0]["agrees"]
    return match[0] if len(match) == 1 else "unmatched"


def summarize(packet):
    events = packet["events"]
    all_cells = [c for e in events for c in e["cells"]]
    return dict(proof=pin(packet), events=len(events), tables=sum(len(r["readings"]) for r in events),
                preliminary=sum(all(e["strict"][k] == "same" for k in KINDS) for e in events),
                periodic_possible=sum(e["clock"]["possible"] for e in events),
                current_printed=sum(bool(e["period"]["current"]["statement"]) for e in events),
                printed=len(all_cells), bases=Counter(c["basis"] for c in all_cells),
                agreement=Counter("/".join([c["basis"], c["role"], *c["agrees"]]) for c in all_cells),
                outcomes={key: {k: Counter(outcome(e["cells"], k, key) for e in events) for k in KINDS}
                          for key in ("previous", "current")}, trials_run=0, strategy_input_approved=False,
                historical_delivery_verified=False, holdout_locked=True)


def report(output=OUTPUT, save=False):
    packet = read(output)
    result = summarize(packet)
    require(result["proof"] == EVIDENCE, "Changed original release evidence")
    if save:
        path = output / "revision-releases" / (EVIDENCE + ".json")
        if not path.exists():
            write_json(path, packet)
        require(pin(json.loads(path.read_bytes())) == EVIDENCE, "Saved revision register changed")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--save", action="store_true")
    print(json.dumps(report(save=parser.parse_args().save), sort_keys=True))
