"""Reopen both sources for the fixed joint exhibit observations using separate table checks."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import date
from decimal import Decimal
import gzip
from hashlib import sha256
from html.parser import HTMLParser
import json
import re
import unicodedata

from deepstock.data.store import DataStore, write_json
from scripts.build_sec_event_history import document_url
from scripts.capture_sec_periodic_pairs import OUTPUT, frozen, pin, receipt
from scripts.report_sec_eps_comparisons import printed, statement
from scripts.report_sec_exhibit_eps import FIRST, PILOT
from scripts.report_sec_periodic_eps import CHECKS, KINDS, valid_term
from scripts.report_sec_source_pilot import require

STRICT = "1136d76faac29ec644df0ac88f39f9303f8648a557b1a97d3de0e7f90678c6f6"
SKIP = {"script", "noscript", "style", "ix:hidden", "ix:header", "ix:resources", "template", "head"}
HIDE = re.compile(r"(?:display\s*:\s*none|visibility\s*:\s*(?:hidden|collapse)|font-size\s*:\s*0(?:px|pt)?(?:;|$))", re.I)
REJECT = re.compile(r"\b(?:non.gaap|nongaap|adjusted|weighted|continuing|discontinued|dividend|pro.forma|"
                    r"guidance|outlook|projection|forecast|estimated|comprehensive|shares outstanding|average)\b", re.I)
VOID = set("area base br col embed hr img input link meta param source track wbr".split())


def clean(text):
    return " ".join(unicodedata.normalize("NFKC", text).replace("\u200b", "").split())


class IndependentTable(HTMLParser):
    """Read one table by its physical order. Do not repair or infer missing cells."""
    def __init__(self, ordinal, *, empty_controls=False):
        super().__init__(convert_charrefs=True)
        self.count = -1
        self.ordinal = ordinal
        self.invalid = set()
        self.rows = []
        self.parents = []
        self.depth = 0
        self.row = self.cell = None
        self.ended = False
        self.controls = empty_controls
        self.removed = set()
        self.collapsed_rows = set()

    def handle_starttag(self, tag, attrs):
        if self.ended:
            return
        values = {k: v or "" for k, v in attrs}
        invisible = tag in SKIP or "hidden" in values or HIDE.search(values.get("style", ""))
        if tag not in VOID:
            self.parents.append((tag, bool(invisible)))
        if tag == "table":
            self.count += 1
            if self.depth:
                self.invalid.add("nested")
                self.depth += 1
            elif self.count == self.ordinal:
                self.depth = 1
                if any(x[1] for x in self.parents):
                    self.invalid.add("hidden_table")
        if self.depth != 1:
            return
        if invisible:
            style = values.get("style", "")
            hidden = re.search(r"(?:^|;)\s*display\s*:\s*none\s*(?:!important\s*)?(?:;|$)", style, re.I)
            zero = re.search(r"(?:^|;)\s*font-size\s*:\s*0(?:px|pt)?\s*(?:;|$)", style, re.I)
            if not self.controls or "hidden" in values or "visibility" in style.lower():
                self.invalid.add("hidden_element")
            elif tag == "tr" and hidden:
                self.collapsed_rows.add(len(self.rows))
            elif tag == "td" and hidden and self.row is not None:
                self.removed.add((len(self.rows), len(self.row)))
            elif not (tag == "p" and zero and not hidden):
                self.invalid.add("other_hidden")
        if tag == "tr":
            if self.row is not None:
                self.invalid.add("unclosed_row")
            self.row = []
            self.column_index = 0
        if tag in ("td", "th"):
            if self.cell is not None or self.row is None:
                self.invalid.add("unclosed_cell")
                return
            if values.get("rowspan", "1") != "1":
                self.invalid.add("rowspan")
            width = values.get("colspan", "1")
            if not re.fullmatch("[1-9][0-9]{0,2}", width) or int(width) > 128:
                self.invalid.add("colspan")
                return
            self.cell, self.width = [], int(width)

    def handle_data(self, data):
        if self.depth == 1 and clean(data) and any(x[1] for x in self.parents):
            self.invalid.add("hidden_content")
        if self.depth == 1 and self.cell is not None:
            self.cell.append(data)

    def handle_endtag(self, tag):
        if self.ended:
            return
        if self.depth == 1:
            if tag in ("td", "th"):
                if self.row is None or self.cell is None:
                    self.invalid.add("orphan_cell")
                else:
                    self.row.append((self.column_index, self.column_index + self.width, clean(" ".join(self.cell))))
                    self.column_index += self.width
                self.cell = None
            elif tag == "tr":
                if self.row is None or self.cell is not None:
                    self.invalid.add("orphan_row")
                else:
                    self.rows.append(self.row)
                self.row = None
        if tag == "table" and self.depth:
            self.depth -= 1
            if self.depth == 0:
                self.ended = True
        if tag not in VOID:
            for j in range(len(self.parents) - 1, -1, -1):
                if self.parents[j][0] == tag:
                    del self.parents[j:]
                    break

    def valid(self):
        return self.ended and not self.invalid and self.row is None and self.cell is None and bool(self.rows)


def dated(rows, n, column, form, day):
    """Independently require an explicit day, year and period in the matching column."""
    end = date.fromisoformat(day)
    relevant = [text for row in rows[:n] for start, stop, text in row
                if start <= column[0] and column[1] <= stop and text]
    header = " ".join(relevant)
    if re.search(r"\b(?:six|nine|6|9|39|26)[ -](?:months?|weeks?)\b|year.to.date|prior year|year to date|variance|change", header, re.I):
        return False
    quarter = bool(re.search(r"\b(?:quarters?|(?:three|3) months?|(?:thirteen|13) weeks?) end(?:ed|ing)\b", header, re.I))
    year = bool(re.search(r"\b(?:years?|(?:twelve|12) months?|(?:52|53) weeks?) end(?:ed|ing)\b", header, re.I))
    if quarter == year or (form == "10-Q") != quarter:
        return False
    month = "January February March April May June July August September October November December".split()[end.month - 1]
    alias = month + "|" + month[:3] + r"\.?" + (r"|Sept\.?" if end.month == 9 else "")
    pattern = (r"\b(?:(?:" + alias + r")\s+0?" + str(end.day) + r"\s*,?\s+"
               + str(end.year) + r"|0?" + str(end.month) + r"/0?" + str(end.day) + "/" + str(end.year) + r")\b")
    years = set(re.findall(r"\b20[12][0-9]\b", header))
    return years == {str(end.year)} and len(re.findall(pattern, header, re.I)) == 1


def cell_proof(rows, location):
    n, j = location["row"], location["cell"]
    if n >= len(rows) or j >= len(rows[n]):
        return "position"
    row = rows[n]
    left, right, text = row[j]
    if [left, right] != location["column"]:
        return "column"
    prefix = next((s for _, _, s in row[:j][::-1] if s), "")
    suffix = next((s for _, _, s in row[j + 1:] if s), "")
    if prefix.endswith(("(", "-", "+", "\u2212", "\u2013", "\u2014")) or suffix.startswith((")", "%")):
        return "split_sign"
    value = printed(text)
    if value is None or value.as_tuple() != Decimal(location["signed"]).as_tuple():
        return "amount"
    name = " ".join(x[2] for x in row[:j])
    if not re.search(r"\b" + location["kind"] + r"\b", name, re.I) or REJECT.search(name):
        return "row_label"
    context = " ".join(vals[0][2] for vals in rows[location["start"]:n + 1] if vals)
    if REJECT.search(context) or not (re.search(r"\b(?:eps|per[- ](?:common |ordinary )?share)\b", context, re.I)
                                      and re.search(r"\b(?:earnings|income|loss|profit|eps)\b", context, re.I)):
        return "earnings_context"
    if not dated(rows, n, [left, right], location["form"], location["end"]):
        return "timing_column"
    return "verified"


def projection(reader, refs):
    """Keep row indices stable by leaving an empty row in place of a non-displayed row."""
    rows, positions = [], {}
    for n, source in enumerate(reader.rows):
        reduced, offset = [], 0
        for i, (left, right, text) in enumerate(source):
            if n in reader.collapsed_rows or (n, i) in reader.removed:
                if text:
                    return "hidden_value"
                continue
            width = right - left
            positions[n, i] = (len(reduced), [offset, offset + width])
            reduced.append((offset, offset + width, text))
            offset += width
        rows.append(reduced)
    adjusted = []
    for loc in refs:
        key = (loc["row"], loc["cell"])
        if key not in positions:
            return "lost_cell"
        number, interval = positions[key]
        # Require stable membership and displacement within each period heading.
        for n, row in enumerate(reader.rows[:loc["row"]]):
            for j, (left, right, text) in enumerate(row):
                if not text or not re.search(r"\b(?:20[12]\d|ended|ending|quarters?|months?|weeks?|years?)\b", text, re.I):
                    continue
                a, b = positions[n, j][1]
                before = left <= loc["column"][0] and loc["column"][1] <= right
                after = a <= interval[0] and interval[1] <= b
                if before != after or (before and loc["column"][0] - left != interval[0] - a):
                    return "display_timing_column"
        adjusted.append(dict(loc, cell=number, column=interval))
    if adjusted[0]["column"] != adjusted[1]["column"]:
        return "display_column"
    for loc in adjusted:
        reason = cell_proof(rows, loc)
        if reason != "verified":
            return "display_" + reason
    return "verified"


def exhibit(raw, chosen, *, empty_controls=False):
    if len(chosen) != 2 or {x["kind"] for x in chosen} != set(KINDS):
        return "scope"
    one, two = chosen
    if one["table"] != two["table"] or one["column"] != two["column"] or one["row"] == two["row"]:
        return "different_positions"
    reader = IndependentTable(one["table"], empty_controls=empty_controls)
    reader.feed(raw)
    reader.close()
    if not reader.valid():
        return "markup"
    if not any("$" in text for row in reader.rows for _, _, text in row):
        return "currency"
    for c in chosen:
        reason = cell_proof(reader.rows, c)
        if reason != "verified":
            return reason
    return projection(reader, chosen) if empty_controls else "verified"


def delivery(row):
    ref = row["source"]
    data = gzip.decompress((PILOT / "raw" / (ref["version"] + ".json.gz")).read_bytes())
    content = json.loads(data)
    require(sha256(data).hexdigest() == ref["version"] and content["observed_at"] == ref["observed"]
            and content["url"] == document_url(row["cik"], row["accession"], ref["exhibit"])
            and content["http_status"] == 200, "Different exhibit receipt")
    return content["body"]


def inspect(output=OUTPUT):
    from lxml import etree

    pairs, store = frozen(), DataStore(output)
    packet = json.loads((output / "periodic-eps" / (CHECKS + ".json")).read_bytes())
    snapshots = json.loads((output / "exhibit-eps" / (FIRST + ".json")).read_bytes())
    require(pin(packet) == CHECKS and pin(snapshots) == FIRST and snapshots["terms"] == CHECKS, "Wrong EPS scope")
    cases = []
    for row, pair, eps in zip(snapshots["releases"], pairs, packet["events"], strict=True):
        if not row["form"] or not all(row[k] == "same" for k in KINDS):
            continue
        current = pair["current"]
        require(row["index"] == pair["index"] == eps["index"] and int(row["cik"]) == int(current["cik"])
                and row["period"] == current["period"] and row["form"] == current["form"] and eps["single"],
                "Wrong accession or issuer")
        chosen = [c for c in row["cells"] if c["form"] == row["form"] and c["end"] == row["period"]]
        release = delivery(row)
        reason = exhibit(release, chosen)
        expanded = exhibit(release, chosen, empty_controls=True)
        durations = {(eps[k]["current"]["start"], eps[k]["current"]["end"]) for k in KINDS}
        spans = [(date.fromisoformat(b) - date.fromisoformat(a)).days + 1 for a, b in sorted(durations)]
        duration = (len(durations) == 1 and all(b == current["period"] and valid_term(row["form"], a, b)
                                               for a, b in durations)
                    and spans[0] in (range(89, 93) if row["form"] == "10-Q" else (364, 365, 366, 371)))
        raw, ref = receipt(output, store, current)
        doc = etree.HTML(raw.encode("utf-8"), parser=etree.HTMLParser(no_network=True, encoding="utf-8"))
        support = statement(doc, current, packet["terms"][current["url"]], eps, "current")
        cases.append(dict(index=row["index"], cik=row["cik"], form=row["form"], possible=row["possible"],
                          exhibit=row["source"]["version"], posted=row["accepted"], release_check=reason,
                          periodic=ref["body_sha256"], periodic_check=support, spans=spans, duration=duration,
                          positions=pin(chosen), both=bool(duration and support["common"] and reason == "verified"),
                          expanded=expanded, confirmed=bool(duration and support["common"] and expanded == "verified")))
    require(len(cases) == 54 and sum(c["possible"] for c in cases) == 9, "Unexpected exhibit set")
    return cases


def count(cases):
    return dict(events=len(cases), exhibits=Counter(x["release_check"] for x in cases),
                filed=sum(bool(x["periodic_check"]["common"]) for x in cases),
                duration=sum(x["duration"] for x in cases), both=sum(x["both"] for x in cases),
                issuers=len({x["cik"] for x in cases if x["both"]}),
                forms=Counter(x["form"] for x in cases if x["both"]),
                expanded=Counter(x["expanded"] for x in cases), confirmed=sum(x["confirmed"] for x in cases),
                confirmed_forms=Counter(x["form"] for x in cases if x["confirmed"]),
                confirmed_issuers=len({x["cik"] for x in cases if x["confirmed"]}))


def report(output=OUTPUT, *, save=False):
    cases = inspect(output)
    data = dict(cases=cases, source=FIRST, periodic=CHECKS, strategy_input_approved=False, trials_run=0,
                historical_delivery_verified=False, holdout_locked=True)
    strict = [{k: v for k, v in c.items() if k not in ("expanded", "confirmed")} for c in cases]
    require(pin(dict(data, cases=strict)) == STRICT and all(not x["both"] or x["confirmed"] for x in cases),
            "Strict exhibit check changed")
    key = pin(data)
    if save:
        path = output / "exhibit-pairs" / (key + ".json")
        if not path.exists():
            write_json(path, data)
        require(pin(json.loads(path.read_bytes())) == key, "Changed dual reading")
    return dict(strict=STRICT, all=count(cases), possible=count([r for r in cases if r["possible"]]),
                other=count([r for r in cases if not r["possible"]]), evidence=key,
                historical_delivery_verified=False, holdout_locked=True, strategy_input_approved=False, trials_run=0)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    args = cli.parse_args()
    print(json.dumps(report(save=args.save), sort_keys=True))
