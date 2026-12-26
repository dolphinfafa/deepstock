"""Offline development-only structural coverage of annual and quarterly SEC text."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from datetime import date, datetime
import gzip
from hashlib import sha256
import json
import re
import statistics
import unicodedata

from deepstock.data.store import DataStore, write_json
from scripts.capture_sec_periodic_pairs import OUTPUT, documents, frozen, manifest, pin, receipt
from scripts.report_sec_periodic_coverage import MONTHS, read_tables, timing
from scripts.report_sec_source_pilot import canonical, require

RECEIPTS = "57303864b44dc909f84369c599bc9b755e4f4840b3827d44a6c8225424ffe1f5"
FACTS = {"dei:entitycentralindexkey": "cik", "dei:documentperiodenddate": "period", "dei:documenttype": "form"}
HIDDEN = re.compile(r"(?:^|;)\s*(?:display\s*:\s*none|visibility\s*:\s*hidden)\s*(?:!important\s*)?(;|$)", re.I)
BLOCK = set("div br td tr th p section h1 h2 h3 h4 h5 h6 li table article hr".split())
IGNORE = {"head", "style", "script", "title", "noscript", "ix:header", "ix:hidden", "ix:resources", "ix:references"}
KINDS = ("risk", "mdna")
THRESHOLD = 200
PROJECTION = "periodic-structure-v1"
SECTIONS = "c3faf5339d0513d73e17f1f53c8fa2fae18b3eafa3873c0c33b9c3e13a0cff07"


def parse_period(value):
    """Use only unambiguous SEC English dates and US numeric dates."""
    if re.fullmatch(r"\d{4}-\d\d-\d\d", value):
        return date.fromisoformat(value).isoformat()
    cleaned = value.replace(",", " ").replace(".", " ").replace("/", " ").replace("-", " ")
    month, d, year = cleaned.split()
    if not month.isdigit():
        candidates = [i for i, m in enumerate(MONTHS, 1) if month.lower() in (m[:3].lower(), m.lower())]
        if month.lower() == "sept":
            candidates = [9]
        month, = candidates
    if len(year) != 4:
        raise ValueError("Expected four-digit year")
    return date(int(year), int(month), int(d)).isoformat()


def check_facts(facts, row):
    """Keep co-registrants separate. Require agreement on the form and fiscal end."""
    seen = defaultdict(set)
    for name, value in facts:
        try:
            token = int(value) if name == "cik" else parse_period(value) if name == "period" else value.upper()
        except (ValueError, OverflowError):
            return "unreadable_" + name
        seen[name].add(token)
    if row["cik"] not in seen["cik"]:
        return "issuer_mismatch"
    for field in ("form", "period"):
        if seen[field] != {row[field]}:
            return field + "_mismatch"
    return "single" if len(seen["cik"]) == 1 else "multiple_registrants"


def normalize(s):
    value = unicodedata.normalize("NFKC", s).replace("\u200b", "").replace("\u00ad", "")
    return " ".join(value.split())


def structural(body):
    """Flatten visible content, preserving block boundaries. Never resolve remote resources."""
    from lxml import etree

    parser = etree.HTMLParser(no_network=True, encoding="utf-8")
    root = etree.HTML(body.encode("utf-8"), parser=parser)
    require(root is not None, "Unparseable filing")
    facts = []
    for e in root.iter("ix:nonnumeric"):
        name = FACTS.get((e.get("name") or "").lower())
        if name:
            facts.append([name, normalize("".join(e.itertext()))])
    tokens = []

    def visit(elem):
        tag = elem.tag
        if not isinstance(tag, str) or tag in IGNORE or "hidden" in elem.attrib:
            return
        style = elem.get("style")
        if style and HIDDEN.search(style):
            return
        if tag in BLOCK:
            tokens.append("\n")
        if elem.text:
            tokens.append(elem.text.replace("\n", " ").replace("\r", " "))
        for child in elem:
            visit(child)
            if child.tail:
                tokens.append(child.tail.replace("\n", " ").replace("\r", " "))
        if tag in BLOCK:
            tokens.append("\n")

    visit(root)
    lines = [normalize(s) for s in "".join(tokens).split("\n")]
    return {"facts": sorted(facts), "text": "\n".join(s for s in lines if s)}


def projection(body, ref, cache=None):
    """Cache only on the collection host. Final verification re-parses the originals."""
    if cache is None:
        return structural(body)
    target = cache / (ref["version"] + ".json.gz")
    if target.exists():
        record = json.loads(gzip.decompress(target.read_bytes()))
        require(record["raw"] == ref["raw_sha256"] and record["projection"] == PROJECTION
                and record["derived"] == pin(record["data"]), "Projection mismatch")
        return record["data"]
    data = structural(body)
    record = dict(raw=ref["raw_sha256"], projection=PROJECTION, derived=pin(data), data=data)
    target.parent.mkdir(exist_ok=True, parents=True)
    temp = target.with_suffix(".partial")
    temp.write_bytes(gzip.compress(canonical(record), mtime=0))
    temp.replace(target)
    return data


# These titles refer to different parts of Form 10-Q. Item 2 of Part II is not MD&A.
LABEL = re.compile(r"^(?:part[ \t]+(?P<part>ii|i)[\s.,:\-()\u2013\u2014]{1,12})?item"
                   r"[\s.:]{0,12}(?P<number>\d{1,2}(?:[ \t]?[abc])?)(?![a-z0-9])", re.I | re.M | re.ASCII)
SEPARATOR = re.compile(r"[\s|,.:;()\-\u2013\u2014]+")
NUMBERS = {"10-K": {"risk": "1a", "mdna": "7"}, "10-Q": {"risk": "1a", "mdna": "2"}}
PARTS = {"10-K": {"risk": "i", "mdna": "ii"}, "10-Q": {"risk": "ii", "mdna": "i"}}
ENDINGS = {
    ("10-K", "risk"): {"1b", "1c", "2"}, ("10-K", "mdna"): {"7a", "8"},
    ("10-Q", "risk"): {"2", "3", "4", "5", "6"}, ("10-Q", "mdna"): {"3", "4"},
}
CAPTION = {
    "risk": re.compile(r"risk\s+factors?\b", re.I),
    "mdna": re.compile(r"management(?:\s*['\u2019\u2018]?\s*s)?\s+discussion\s+(?:and|&)\s+analysis\b"
                       r"(?:\s+of\s+financial\s+condition\s+(?:and|&)\s+results\s+of\s+operations)?", re.I),
}
NEXT = {
    "1b": r"unresolved\s+staff", "1c": r"cyber\s*security", "2": r"properties|unregistered\s+sales(?:\s+of\s+(?:equity\s+)?securities)?",
    "3": r"quantitative|defaults?\s+upon", "4": r"controls?\s+and|mine\s+safety",
    "5": r"other\s+information", "6": r"exhibits?", "7a": r"quantitative", "8": r"financial\s+statements?",
}
END_TITLE = {k: re.compile(v, re.I) for k, v in NEXT.items()}
REFER = re.compile(r"\b(?:incorporated\s+(?:herein\s+)?by\s+reference|refer\s+to|see\s+(?:part|item|our|the)|"
                   r"(?:our|the)\s+(?:annual\s+report|form\s+10-k))\b", re.I)
NO_CHANGE = re.compile(
    r"\b(?:no\s+(?:(?:other|additional|significant|material|substantial|new)\s+){0,4}"
    r"(?:changes?|(?:risk\s+)?factors?|risks?|updates?)|"
    r"(?:not|not\s+been)\s+(?:(?:any|otherwise|materially|significantly|material|substantially)\s+){0,4}"
    r"(?:changes?|changed|modified|differ(?:ent)?|occurred|altered)|"
    r"remain(?:ed|s)?\s+(?:materially\s+|substantially\s+)?unchanged)\b", re.I)
WORDS = re.compile(r"[A-Za-z]+")
INLINE = re.compile(r"^\s+(?:of|in|above|below|from|as\s+set\s+forth)\b", re.I)


def headings(text):
    found = []
    for match in LABEL.finditer(text):
        number = match["number"].replace(" ", "").replace("\t", "").lower()
        pos = match.end()
        sep = SEPARATOR.match(text, pos)
        if sep:
            pos = sep.end()
        part = (match["part"] or "").lower()
        found.append((match.start(), pos, part, number))
    return found


def title_end(text, heading, form, kind):
    _, pos, part, number = heading
    if number != NUMBERS[form][kind] or (part and part != PARTS[form][kind]):
        return None
    label = CAPTION[kind].match(text, pos, pos + 240)
    if not label or INLINE.match(text[label.end():label.end() + 46].split("\n", 1)[0]):
        return None
    return label.end()


def classify(body, kind):
    words = len(WORDS.findall(body))
    clean = " ".join(body.split())
    unchanged = kind == "risk" and bool(NO_CHANGE.search(clean[:900]))
    reference = bool(REFER.search(clean[:900]))
    exception = unchanged and bool(re.search(r"\b(?:except|however|apart from|other than|with the exception)\b",
                                             clean[:1200], re.I))
    if unchanged:
        status = "unchanged_wording"
    elif words < THRESHOLD and reference:
        status = "short_reference"
    elif words < THRESHOLD:
        status = "short"
    else:
        status = "long"
    return dict(status=status, words=words, reference=reference, unchanged=unchanged, qualified=exception)


def valid_end(text, offset, num, form, kind):
    head = text[offset:offset + 180].lower()
    if num == "2" and not head.startswith("properties" if form == "10-K" else "unregistered"):
        return False
    if num in {"3", "4"} and not head.startswith(
            {"mdna": {"3": "quantitative", "4": "control"}, "risk": {"3": "default", "4": "mine"}}[kind][num]):
        return False
    caption = END_TITLE[num].match(text, offset, offset + 128)
    return bool(caption and not INLINE.match(text[caption.end():caption.end() + 40].split("\n", 1)[0]))


def contents(text, items, start, pos, repeated):
    """Reject index entries with page pointers, neighboring items or a nearby contents title."""
    if pos >= len(text) * .12:
        return False
    crowded = sum(abs(h[0] - pos) < 550 for h in items) >= 4
    pointer = bool(re.match(r"[\s.()\-\u2013\u2014]{0,60}(?:[A-Z]-)?\d{1,3}(?![\d,])",
                            text[start:start + 72]))
    title = bool(re.search(r"\b(?:table\s+of\s+contents|index\s+to\s+form\s+10-[kq])\b",
                           text[max(0, pos - 2800):pos], re.I))
    return (pointer and (repeated or crowded or title)) or (crowded and (title or repeated))


def extract(text, items, form, kind):
    """Use typed headings and the next item. Keep stubs, missing ends and duplicate bodies apart."""
    valid = []
    matched = stubs = unbounded = toc = 0
    for i, h in enumerate(items):
        start = title_end(text, h, form, kind)
        if start is None:
            continue
        matched += 1
        repeated = any(title_end(text, h2, form, kind) is not None for h2 in items[i + 1:])
        if contents(text, items, start, h[0], repeated):
            toc += 1
            continue
        end = None
        for candidate in items[i + 1:]:
            pos, offset, part, num = candidate
            if title_end(text, candidate, form, kind) is not None:
                break
            if num in ENDINGS[form, kind] and (not part or part == PARTS[form][kind]):
                if valid_end(text, offset, num, form, kind):
                    end = pos
                    break
            if part and part != PARTS[form][kind]:
                break
        if end is None:
            unbounded += 1
            continue
        body = text[start:end]
        info = classify(body, kind)
        if info["words"] <= 4 and not (info["unchanged"] or info["reference"]):
            stubs += 1
            continue
        valid.append(dict(info, start=start, stop=end, digest=sha256(body.encode()).hexdigest()))
    report = dict(headings=matched, contents=toc, stubs=stubs, unbounded=unbounded, candidates=len(valid))
    if valid and unbounded:
        return dict(report, status="repeated_or_unbounded", words=None)
    if len(valid) == 1:
        return {**report, **valid[0]}
    status = ("ambiguous" if valid else "unbounded" if unbounded else "stub" if stubs else "only_contents" if toc else "no_heading")
    return dict(report, status=status, words=None)


def measure(row, data):
    identity = check_facts(data["facts"], row)
    text = data["text"]
    labels = headings(text)
    fields = {kind: extract(text, labels, row["form"], kind) for kind in KINDS}
    return dict(form=row["form"], identity=identity, normalized_sha256=sha256(text.encode()).hexdigest(),
                facts_sha256=pin(data["facts"]), **fields)


def pair_flags(current, prior):
    ids = {d["identity"] for d in (current, prior)}
    same = ids <= {"single", "multiple_registrants"}
    single = ids == {"single"}
    result = {"pair": 1, "identified": int(same), "sole_registrant": int(single)}
    for field in KINDS:
        sides = [d[field] for d in (current, prior)]
        found = all(s["words"] is not None for s in sides)
        usable = all(s["status"] == "long" for s in sides)
        result[field + "_bounded"] = int(same and found)
        result[field + "_long"] = int(same and usable)
        result[field + "_long_sole"] = int(single and usable)
        result[field + "_unchanged_either"] = int(any(s.get("unchanged", False) for s in sides))
    result["both_long"] = int(result["mdna_long"] and result["risk_long"])
    result["both_long_sole"] = int(single and result["both_long"])
    return result


def length_summary(rows, kind):
    selected = [d[kind] for d in rows]
    words = sorted(s["words"] for s in selected if s["words"] is not None)
    return dict(status=Counter(s["status"] for s in selected), bounded=len(words),
                median=statistics.median(words) if words else None, minimum=min(words, default=None),
                maximum=max(words, default=None), contents_removed=sum(s["contents"] for s in selected),
                qualified_wording=sum(bool(s.get("qualified")) for s in selected),
                unbounded_heads=sum(s["unbounded"] for s in selected))


def summarize(pairs, parsed):
    _, matches = read_tables()
    forms, timing_groups = defaultdict(Counter), defaultdict(Counter)
    missing = Counter()
    for p, m in zip(pairs, matches, strict=True):
        require(p["index"] == int(m["index"]) and p["session"] == m["session"], "Wrong event order")
        if not p["current"]:
            missing["no_current"] += 1
            continue
        row = p["current"]
        condition = timing(datetime.fromisoformat(row["accepted"]), date.fromisoformat(row["filed"]),
                           date.fromisoformat(p["session"]), datetime.fromisoformat(m["results_accepted_utc"]))[0]
        when = "time_screen_only" if condition.endswith("_possible") else "after_screen"
        timing_groups[when]["current"] += 1
        if len(p["candidates"]) != 1:
            missing["unpaired_" + row["form"]] += 1
            continue
        prior = p["candidates"][0]
        this, previous = parsed[row["url"]], parsed[prior["url"]]
        require(row["form"] == prior["form"] == this["form"] == previous["form"], "Cross-form pair")
        flags = pair_flags(this, previous)
        forms[row["form"]].update(flags)
        timing_groups[when].update(flags)
    details = {}
    for form in ("10-K", "10-Q"):
        rows = [x for x in parsed.values() if x["form"] == form]
        details[form] = dict(documents=len(rows), identity=Counter(x["identity"] for x in rows),
                             **{kind: length_summary(rows, kind) for kind in KINDS})
    require(len(pairs) == 200 and len(parsed) == 364 and missing.total() + sum(v["pair"] for v in forms.values()) == 200
            and timing_groups["time_screen_only"]["current"] == 40, "Unreconciled document or event counts")
    return dict(events=len(pairs), missing=missing, documents=details, pairs=forms, original_clock=timing_groups)


def replay(output, pairs, cache=None, progress=False):
    store = DataStore(output)
    refs, details = {}, {}
    for i, (url, row) in enumerate(documents(pairs).items(), 1):
        body, ref = receipt(output, store, row)
        require(datetime.fromisoformat(ref["observed_at"]) > datetime.fromisoformat(row["accepted"]),
                "Impossible chronology")
        refs[url] = ref
        projected = projection(body, ref, cache)
        details[url] = measure(row, projected)
        if progress and i % 50 == 0:
            print(json.dumps(dict(verified=i)), flush=True)
    matched = manifest(refs)
    require(matched == json.loads((output / "verified.json").read_bytes()) and matched["receipts_sha256"] == RECEIPTS,
            "Changed original or paired SEC retrieval")
    return details


def report(output=OUTPUT, *, fast=False, save=False, progress=False):
    pairs = frozen()
    require(not (fast and save), "Only a fresh parse can produce a retained evidence index")
    details = replay(output, pairs, output / PROJECTION if fast else None, progress)
    result = summarize(pairs, details)
    key = pin(details)
    require(key == SECTIONS, "Changed filing projection or section offsets")
    if save:
        path = output / "section-index" / (key + ".json")
        if not path.exists():
            write_json(path, details)
        require(json.loads(path.read_bytes()) == details, "Index verification failed")
    return dict(result, sections_sha256=key, receipts_sha256=RECEIPTS, fresh_parse=not fast,
                historical_delivery_verified=False, similarity_computed=False, strategy_input_approved=False,
                trials_run=0, orders_authorized=False)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--save-index", action="store_true", help="Retain only offsets and signatures beside native receipts")
    options = p.parse_args()
    print(json.dumps(report(save=options.save_index), sort_keys=True, allow_nan=False))
