"""Visible EPS tables in the frozen 8-K results exhibits, independently of subsequent periodic amounts."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from datetime import date, datetime
from decimal import Decimal
import gzip
from hashlib import sha256
import json
import re

from deepstock.data.store import write_json
from deepstock.strategies.us.sec_events.rules import html_to_text
from scripts.build_sec_event_history import document_url
from scripts.capture_sec_periodic_pairs import BASE, OUTPUT, SOURCE, frozen, pin
from scripts.report_sec_eps_comparisons import ancestor, shown
from scripts.report_sec_periodic_eps import CHECKS, KINDS
from scripts.report_sec_periodic_sections import IGNORE, normalize
from scripts.report_sec_source_pilot import EVENTS, TEXT, require, select

PILOT = BASE / "sec-news-20261225"
VERSION = "results-tables-1"
FIRST = "ff116c1a131a955fd108c24af13adcf74e364618cb41785e683f3070d56d8a22"
MONTHS = "jan feb mar apr may jun jul aug sep oct nov dec".split()
MONTH = r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\.?"
FULL = re.compile(r"\b(" + MONTH + r")\s+([0-3]?\d),?\s+(20[12]\d)\b", re.I)
SHORT = re.compile(r"\b(" + MONTH + r")\s+([0-3]?\d)\s*,?\s*$", re.I)
YEAR = re.compile(r"^(20[12]\d)$")
NUMERIC = re.compile(r"\b([01]?\d)/([0-3]?\d)/(20[12]\d)\b")
QUARTER = re.compile(r"\b(?:quarters?|(?:three|3)[ -]+months?|(?:13|thirteen)[ -]+weeks?)(?:\s+periods?)?\s+end(?:ed|ing)\b", re.I)
ANNUAL = re.compile(r"\b(?:years?|(?:twelve|12)[ -]+months?|(?:52|53|fifty[ -]two|fifty[ -]three)[ -]+weeks?)"
                    r"(?:\s+periods?)?\s+end(?:ed|ing)\b", re.I)
WRONG_TERM = re.compile(r"\b(?:six|6|nine|9|26|39|twenty[ -]six|thirty[ -]nine)[ -]+(?:months?|weeks?)\b|"
                        r"\b(?:year[ -]to[ -]date|ytd|half year|quarter and|and (?:fiscal )?years? ended)\b", re.I)
AVOID = re.compile(r"\b(?:non[ -]?gaap|adjusted|pro[ -]forma|reconcil(?:e|iation)|outlook|guidance|projected|"
                   r"forecast|estimated|estimates|segment (?:earnings|profit|results)|constant currency)\b", re.I)
NON_EPS = re.compile(r"\b(?:weighted|average|shares? outstanding|share count|number of|dividends?|"
                     r"discontinued|continuing|operations per share|comprehensive|participating|"
                     r"preferred|convertible|book value|cash flow|core|normalized|dilutive|impact|change|growth|"
                     r"underlying|adjustments?|noncontrolling|excluding|class [ab]|denominator)\b|%", re.I)
CONCEPT = re.compile(r"\b(?:basic|diluted)\b", re.I)
UNIT = re.compile(r"\b(?:per[- ]+(?:(?:common|ordinary|diluted|basic|common voting|ordinary common) )?shares?|eps)\b", re.I)
PROFIT = re.compile(r"\b(?:earnings|net income|income|net loss|loss|profit|eps)\b", re.I)
DOLLARS = re.compile(r"\$|\b(?:USD|U\.?S\.?\s+dollars?)\b", re.I)
FOREIGN = re.compile(r"\b(?:CAD|CNY|EUR|GBP|RMB|AUD|HKD|JPY|Canadian dollars?|euros?|yen)\b|(?:CA?|A|HK)\$|[\u00a3\u20ac\u00a5]", re.I)
CASH = re.compile(r"(?:\$\(?|\(\$?|-?\$?|\$-)(?:[0-9]*\.[0-9]{1,4})\)?$")


def number(value):
    """A complete displayed amount. A split sign, percentage or digit group is not silently repaired."""
    if re.search(r"\d\s+\d", value):
        return None
    token = re.sub(r"\s+", "", value.replace("\u2212", "-"))
    if not CASH.fullmatch(token):
        return None
    text = token.replace("$", "")
    if text.startswith("(") and text.endswith(")"):
        text = "-" + text[1:-1]
    if "(" in text or ")" in text or not re.fullmatch(r"-?\d*\.\d{1,4}", text):
        return None
    return format(Decimal(text), "f")


def visible(node):
    if any(not isinstance(x.tag, str) or x.tag in IGNORE or not shown(x) for x in node.iterdescendants()):
        return None
    return normalize(" ".join(node.itertext()))


def span(cell, key):
    value = cell.get(key, "1")
    return int(value) if re.fullmatch("[1-9][0-9]{0,2}", value) and int(value) <= 128 else None


def grid(table):
    """Map actual cells to inclusive start and exclusive end columns. Reject overlap."""
    if not shown(table) or table.find(".//table") is not None:
        return []
    rows, busy = [], {}
    for idx, tr in enumerate(table.iter("tr")):
        if ancestor(tr, "table") != table:
            return []
        current = []
        col = 0
        for element in tr:
            if element.tag not in ("th", "td"):
                continue
            width, height = span(element, "colspan"), span(element, "rowspan")
            if not width or not height:
                return []
            while busy.get(col, -1) > idx:
                col += 1
            if col + width > 512 or any(busy.get(c, -1) > idx for c in range(col, col + width)):
                return []
            for c in range(col, col + width):
                busy[c] = idx + height
            value = visible(element) if shown(element) else None
            current.append((col, col + width, value))
            col += width
        rows.append(current)
    if max(busy.values(), default=0) > len(rows):
        return []
    return rows


def safe_date(y, m, d):
    try:
        return date(int(y), MONTHS.index(m.lower()[:3]) + 1 if not m.isdigit() else int(m), int(d)).isoformat()
    except ValueError:
        return None


def dates(text):
    found = set()
    for pattern in (FULL, NUMERIC):
        for m, d, y in pattern.findall(text):
            found.add(safe_date(y, m, d))
    return found


def header(rows, n, left, right):
    """Accept explicit duration and date along the same column, independent of any expected end."""
    context = [(i, a, b, v) for i, prior in enumerate(rows[:n]) for a, b, v in prior
               if v and a <= left and right <= b]
    terms, stamp, short, source = set(), set(), [], []
    for i, a, b, v in context:
        if WRONG_TERM.search(v) or AVOID.search(v) or re.search(r"\b(?:prior|variance|change|%|continuing)\b", v, re.I):
            return None
        found = dates(v)
        if QUARTER.search(v):
            terms.add("10-Q")
        if ANNUAL.search(v):
            terms.add("10-K")
        end = SHORT.search(v)
        if end:
            short.append((i, *end.groups()))
        if YEAR.fullmatch(v):
            for r, m, day in short:
                if 0 < i - r <= 3:
                    found.add(safe_date(v, m, day))
        if found or end or QUARTER.search(v) or ANNUAL.search(v):
            source.append([i, a, b, pin(v)])
        stamp.update(found)
    if len(terms) != 1 or len(stamp) != 1 or None in stamp:
        return None
    return [terms.pop(), stamp.pop(), source]


def label(row):
    """Use the leftmost text only. Never build a concept from a numeric value."""
    for _, _, text in row:
        if text is None or not text or text == "$":
            continue
        if re.search("[A-Za-z]", text):
            return text
        return ""
    return ""


def concept(rows, i):
    item = label(rows[i])
    terms = set(x.lower() for x in CONCEPT.findall(item))
    if len(terms) != 1 or NON_EPS.search(item) or AVOID.search(item):
        return None
    name = terms.pop()
    context = item
    for p in range(i, max(-1, i - 5), -1):
        if p < i:
            prev = label(rows[p])
            if NON_EPS.search(prev) or AVOID.search(prev):
                break
            if not prev:
                if any(v and number(v) is not None for _, _, v in rows[p]):
                    break
                continue
            if CONCEPT.search(prev) and (name != "diluted" or "basic" not in prev.lower()):
                break
            if not (CONCEPT.search(prev) or UNIT.search(prev) or PROFIT.search(prev)):
                break
            context = prev + " " + context
        if UNIT.search(context) and PROFIT.search(context):
            return name, p, pin(context)
    return None


def dollars(row, index):
    amount = row[index][2]
    if not amount or number(amount) is None:
        return None
    if any(r[2] is None for r in row):
        return None
    before = next((v for _, _, v in row[:index][::-1] if v), "")
    after = next((v for _, _, v in row[index + 1:] if v), "")
    if before in ("-", "\u2212", "+", "(", "\u2014", "\u2013", "$(", "($") or after in (")", "%", "\u2030"):
        return None
    return number(amount)


def table_candidates(rows, serial, counts):
    all_text = " ".join(text for line in rows for _, _, text in line if text)
    if not CONCEPT.search(all_text) or not DOLLARS.search(all_text) or FOREIGN.search(all_text):
        return []
    counts["money_and_concept"] += 1
    if AVOID.search(all_text):
        counts["excluded_table"] += 1
        return []
    choices = []
    for i, row in enumerate(rows):
        parsed = concept(rows, i)
        if not parsed:
            continue
        kind, start, label_sha = parsed
        counts["eps_rows"] += 1
        for pos, (a, b, _) in enumerate(row):
            value = dollars(row, pos)
            if value is None:
                continue
            counts["eps_cells"] += 1
            found = header(rows, i, a, b)
            if not found:
                continue
            form, end, headings = found
            counts["dated"] += 1
            choices.append(dict(table=serial, row=i, start=start, column=[a, b], cell=pos,
                                kind=kind, form=form, end=end, signed=value, headings=headings,
                                label_sha=label_sha))
    return choices


def scan(raw):
    from lxml import etree

    parser = etree.HTMLParser(encoding="utf-8", no_network=True)
    doc = etree.HTML(raw.encode("utf-8"), parser=parser)
    require(doc is not None, "Unparseable selected exhibit")
    counts, candidates = Counter(), []
    for serial, table in enumerate(doc.iter("table")):
        counts["tables"] += 1
        if not any(CONCEPT.search(t) for t in table.itertext()):
            continue
        rows = grid(table)
        if not rows:
            continue
        counts["readable"] += 1
        candidates.extend(table_candidates(rows, serial, counts))
    return dict(counts=dict(counts), cells=candidates)


def classify(cells, kind, form, period, single, target):
    matching = [c for c in cells if c["kind"] == kind and c["form"] == form and c["end"] == period]
    if not matching:
        return "no_dated_exhibit_cell"
    if not single:
        return "multiple_registrants"
    if target["state"] != "unique" or target["end"] != period:
        return "no_unique_periodic_term"
    if len({Decimal(c["signed"]) for c in matching}) != 1:
        return "competing_values"
    if len(matching) != 1:
        return "repeated_position"
    return "same" if Decimal(matching[0]["signed"]) == Decimal(target["signed"]) else "different"


def selected_exhibit(pilot, record, item):
    acc = record["accession"]
    data = json.loads((pilot / "receipts" / (acc + ".json")).read_bytes())["exhibits"]
    extra = pilot / "extra" / (acc + ".json")
    if extra.is_file():
        more = json.loads(extra.read_bytes())
        require(not (data.keys() & more.keys()), "Reused attachment key")
        data.update(more)
    require(item["exhibits"] == len(data) and bool(item["text"]) == bool(data), "Changed release selection")
    if not data:
        return None, None
    name = item["exhibit"]
    version = data[name]
    require(re.fullmatch("[0-9a-f]{64}", version), "Unknown attachment receipt")
    raw = gzip.decompress((pilot / "raw" / (version + ".json.gz")).read_bytes())
    receipt = json.loads(raw)
    require(sha256(raw).hexdigest() == version and receipt["http_status"] == 200
            and receipt["url"] == document_url(record["cik"], acc, name)
            and item["text"] == " ".join(html_to_text(receipt["body"]).split())
            and datetime.fromisoformat(receipt["observed_at"]) > datetime.fromisoformat(record["acceptance_at"]),
            "Changed raw selected exhibit")
    return receipt["body"], dict(version=version, observed=receipt["observed_at"], exhibit=name)


def interpret(i, event, pair, eps, data, source):
    ref = pair["current"]
    require(i == pair["index"] == eps["index"] and pair["session"] == event["session"]
            and (ref is None) == (eps["form"] is None), "Different matched filing")
    outcome = dict(index=i, source=source, accession=event["accession"], cik=event["cik"],
                   accepted=event["acceptance_at"], cutoff=event["decision_cutoff"],
                   counted=data["counts"], cells=data["cells"], form=eps["form"], possible=eps.get("possible"))
    if ref is not None:
        require(int(ref["cik"]) == int(event["cik"]) and ref["form"] == eps["form"], "Different fiscal issuer")
        outcome.update(period=ref["period"], issuer_single=eps["single"], filed=ref["filed"],
                       periodic_accepted=ref["accepted"])
        for k in KINDS:
            outcome[k] = classify(data["cells"], k, ref["form"], ref["period"], eps["single"], eps[k]["current"])
    return outcome


def read(output, progress):
    pairs = frozen()
    packet = json.loads((output / "periodic-eps" / (CHECKS + ".json")).read_bytes())
    selected = select(SOURCE / EVENTS)
    decoded = json.loads(gzip.decompress((PILOT / "text-01.json.gz").read_bytes()))
    require(pin(decoded) == TEXT and pin(packet) == CHECKS and packet["holdout_locked"], "Unverified input selections")
    out = []
    for i, (item, event, pair, eps) in enumerate(zip(decoded, selected, pairs, packet["events"], strict=True)):
        require((i, event["accession"], event["cik"]) == (item["n"], item["accession"], item["cik"]),
                "Changed exhibit identity")
        raw, source = selected_exhibit(PILOT, event, item)
        data = scan(raw) if raw else dict(counts={}, cells=[])
        out.append(interpret(i, event, pair, eps, data, source))
        if progress and len(out) % 50 == 0:
            print(json.dumps(dict(verified=len(out))), flush=True)
    require(len(out) == 200 and sum(x["source"] is not None for x in out) == 198
            and sum(bool(x["form"]) for x in out) == 183 and sum(bool(x["possible"]) for x in out) == 40,
            "Wrong event population")
    return dict(releases=out, text=TEXT, version=VERSION, terms=CHECKS, holdout_locked=True,
                strategy_input_approved=False, historical_delivery_verified=False, trials_run=0)


def scope(rows):
    results = {}
    for k in KINDS:
        results[k] = dict(Counter(r[k] for r in rows))
    return dict(events=len(rows), both=sum(all(r[k] == "same" for k in KINDS) for r in rows),
                either=sum(any(r[k] == "same" for k in KINDS) for r in rows),
                distinct_issuers=len({r["cik"] for r in rows if all(r[k] == "same" for k in KINDS)}), **results)


def summarize(data):
    rows = data["releases"]
    observations = [r for r in rows if r["form"]]
    sums = Counter()
    for r in rows:
        sums.update(r["counted"])
    return dict(events=len(rows), selected=sum(bool(r["source"]) for r in rows),
                has_table=sum(bool(r["counted"].get("tables")) for r in rows),
                eps_label=sum(bool(r["counted"].get("eps_rows")) for r in rows),
                dated=sum(bool(r["cells"]) for r in rows), counts=sums, matches=scope(observations),
                forms={f: scope([r for r in observations if r["form"] == f]) for f in ("10-Q", "10-K")},
                possible=scope([r for r in observations if r["possible"]]),
                other=scope([r for r in observations if not r["possible"]]),
                proof=pin(data), holdout_locked=True, historical_delivery_verified=False,
                strategy_input_approved=False, trials_run=0)


def report(output=OUTPUT, *, progress=False, save=False):
    data = read(output, progress)
    stats = summarize(data)
    require(stats["proof"] == FIRST, "Different exhibit evidence or ordered positions")
    if save:
        file = output / "exhibit-eps" / (stats["proof"] + ".json")
        if not file.exists():
            write_json(file, data)
        require(pin(json.loads(file.read_bytes())) == stats["proof"], "Changed exhibit register")
    return stats


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--progress", action="store_true")
    cli.add_argument("--save", action="store_true")
    args = cli.parse_args()
    print(json.dumps(report(progress=args.progress, save=args.save), sort_keys=True))
