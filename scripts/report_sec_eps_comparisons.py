"""Check signed HTML rows and visible reconciliation tables for the seven retained EPS differences."""
from __future__ import annotations

from collections import Counter
from decimal import Decimal
import json
import re

from deepstock.data.store import DataStore
from scripts.capture_sec_periodic_pairs import OUTPUT, frozen, pin, receipt
from scripts.report_sec_periodic_eps import CHECKS, KINDS
from scripts.report_sec_periodic_sections import HIDDEN, normalize, structural
from scripts.report_sec_source_pilot import require

RESULT = "dcbec5795af919db918d2a03e284fdf8354ba620543b5c5494b12b815dbfa51d"
HEAD = re.compile(r"^(as filed(?: \d{4})?|as (?:previously )?reported)$")
END = re.compile(r"^(post-adoption(?: \d{4})?|as revised)$")
SHARE = re.compile(r"\bper (?:(?:common |ordinary )?share|common and common equivalent shares)\b", re.I)
SPLIT = re.compile(r"\bper[- ](?:common )?share\b[^.]{0,160}\bretroactively adjusted\b[^.]{0,130}"
                   r"\breflect\b[^.]{0,55}\bstock split\b", re.I)


def shown(node):
    return not any(x.tag in ("ix:hidden", "ix:header", "head", "script", "style")
                   or x.get("hidden") is not None or HIDDEN.search(x.get("style", ""))
                   for x in (node, *node.iterancestors()))


def body(node):
    return normalize(" ".join(node.itertext()))


def printed(raw):
    """Parse the visible cell independently from numeric XBRL attributes."""
    if re.search(r"\d\s+\d", raw):
        return None
    value = re.sub(r"\s+", "", raw)
    if not re.fullmatch(r"\$?(?:\(\d*\.\d{1,4}\)|\d*\.\d{1,4})", value):
        return None
    amount = value.removeprefix("$")
    return -Decimal(amount[1:-1]) if amount.startswith("(") else Decimal(amount)


def ancestor(node, tag):
    return next((e for e in node.iterancestors() if e.tag == tag), None)


def statement(doc, source, facts, record, which):
    """Require a common earnings table, identified rows and an exact matching printed amount."""
    tags = list(doc.iter("ix:nonfraction"))
    tables = list(doc.iter("table"))
    checks = {k: [] for k in KINDS}
    for kind in KINDS:
        target = record[kind][which]
        require(target["state"] == "unique", "Unverified EPS term")
        selected = [r for r in facts if r["concept"] == kind and r["state"] == "parsed" and
                    r["start"] == target["start"] and r["end"] == target["end"]]
        require(len(selected) == target["selected"] and source["period"] >= target["end"], "Wrong period")
        for f in selected:
            node = tags[f["i"] - 1]
            name = (node.get("name") or "").split(":")[-1].lower()
            require(name == "earningspershare" + kind and f["id"] == node.get("id")
                    and f["context"] == node.get("contextref") and f["unit"] == node.get("unitref"),
                    "Different table or fact order")
            cell, row, table = (ancestor(node, k) for k in ("td", "tr", "table"))
            if cell is None or row is None or table is None or not shown(node):
                continue
            label, content = body(row).lower(), body(table).lower()
            if not re.search(r"\b" + kind + r"\b", label) or any(k in label for k in KINDS if k != kind):
                continue
            if not SHARE.search(content) or "$" not in content or target["end"][:4] not in content:
                continue
            if printed(body(cell)) == Decimal(target["signed"]):
                checks[kind].append([tables.index(table), list(table.iter("tr")).index(row), f["i"]])
    strict = set.intersection(*({t[0] for t in checks[k]} for k in KINDS))
    return dict(positions=checks, common=sorted(strict))


def layout(table, expected):
    """Check heading order and reconcile the exact first group of amount columns."""
    rows = list(table.iter("tr"))
    year = expected["diluted"]["prior"]["end"][:4]
    opening = body(table).lower()
    if not SHARE.search(opening) or "$" not in opening:
        return None
    evidence = []
    for n, row in enumerate(rows[:8]):
        cols = [body(x).lower() for x in row.xpath("./th|./td") if body(x)]
        found = next((j for j, c in enumerate(cols) if HEAD.fullmatch(c)), None)
        if found is None:
            continue
        group = cols[found:found + 3]
        if (len(group) != 3 or group[1] not in ("adjustment", "revision") or not END.fullmatch(group[-1])
                or not shown(row)):
            continue
        prior_header = " ".join(body(v) for v in rows[:n + 1])
        header_years = re.findall(r"\b20\d\d\b", prior_header)
        if not header_years or year != header_years[0]:
            continue
        kind = "post_adoption" if group[-1].startswith("post-adoption") else "revision"
        if (kind == "post_adoption") != group[0].startswith("as filed"):
            continue
        bases = {}
        for i, tr in enumerate(rows[n + 1:], n + 1):
            cells = [td for td in tr.xpath("./td|./th") if body(td) not in ("", "$")]
            if len(cells) < 4 or not all(shown(v) for v in cells[:4]):
                continue
            labels = [k for k in KINDS if re.search(r"\b" + k + r"\b", body(cells[0]), re.I)]
            if len(labels) != 1:
                continue
            k = labels[0]
            old, adjustment, revised = [printed(body(v)) for v in cells[1:4]]
            tag = "earningspershare" + k
            linked = [x for x in cells[3].iter("ix:nonfraction")
                      if (x.get("name") or "").lower().split(":")[-1] == tag and shown(x)]
            if (len(linked) != 1 or old is None or adjustment is None or revised is None or old == revised
                    or old != Decimal(expected[k]["prior"]["signed"]) or revised != Decimal(expected[k]["copy"]["signed"])):
                continue
            require(k not in bases, "Multiple matching adjustment rows")
            bases[k] = dict(row=i, exact_sum=old + adjustment == revised)
        if set(bases) == set(KINDS):
            evidence.append(dict(heading=n, category=kind, rows=bases))
    require(len(evidence) <= 1, "Multiple qualifying headers")
    return evidence[0] if evidence else None


def markers(text):
    """Disclose textual references separately from exact reconciliations."""
    lines = normalize(text)
    patterns = dict(retroactive_split=SPLIT, long_duration=re.compile(r"\blong.duration\b", re.I),
                    insurance_update=re.compile(r"\b(?:asu|accounting standards update)(?: no\.?)? 2018-12\b", re.I),
                    modified=re.compile(r"\bmodified retrospective\b", re.I),
                    prior_revision=re.compile(r"\brevision of previously issued\b", re.I),
                    discontinued=re.compile(r"\bdiscontinued operations?\b", re.I))
    return {k: [[m.start(), m.end()] for m in exp.finditer(lines)] for k, exp in patterns.items()}


def evidence(store, output, pair, row, terms):
    from lxml import etree

    result = dict(form=row["form"], possible=row["possible"], index=row["index"])
    identities = []
    for which, source in (("prior", pair["candidates"][0]), ("copy", pair["current"])):
        raw, ref = receipt(output, store, source)
        identities.append(ref["body_sha256"])
        doc = etree.HTML(raw.encode(), parser=etree.HTMLParser(encoding="utf-8", no_network=True))
        result[which] = statement(doc, source, terms[source["url"]], row, which)
        if which == "copy":
            links = []
            for n, table in enumerate(doc.iter("table")):
                match = layout(table, row)
                if match:
                    require(all(any(t[:2] == [n, match["rows"][k]["row"]] for t in result["copy"]["positions"][k])
                                for k in KINDS), "Unlinked adjustment")
                    links.append(dict(match, table=n))
            require(len(links) <= 1, "More than one comparative adjustment table")
            result["links"] = links
            result["equivalent_wording"] = [x["table"] for x in links
                                            if "per common and common equivalent shares" in
                                            body(list(doc.iter("table"))[x["table"]]).lower()]
            result["wording"] = markers(structural(raw)["text"])
    result["documents"] = identities
    result["opposite"] = [k for k in KINDS if Decimal(row[k]["prior"]["signed"]) * Decimal(row[k]["copy"]["signed"]) < 0]
    return result


def inspect(output):
    pairs, store = frozen(), DataStore(output)
    path = output / "periodic-eps" / (CHECKS + ".json")
    packet = json.loads(path.read_bytes())
    require(pin(packet) == CHECKS and packet["holdout_locked"], "Unverified EPS packet")
    cases = []
    for pair, row in zip(pairs, packet["events"], strict=True):
        require(pair["index"] == row["index"], "Unexpected event order")
        if not row.get("paired") or not any(row[k]["comparison"] == "different" for k in KINDS):
            continue
        require(all(row[k]["comparison"] == "different" for k in KINDS) and row["all_single"]
                and len(pair["candidates"]) == 1, "Changed comparative selection")
        cases.append(evidence(store, output, pair, row, packet["terms"]))
    require(len(cases) == 7 and sum(v["possible"] for v in cases) == 1, "Unreconciled EPS comparisons")
    return cases


def summarize(rows):
    categories = Counter()
    for r in rows:
        if r["links"]:
            categories[r["links"][0]["category"]] += 1
        elif r["wording"]["retroactive_split"]:
            categories["split_language"] += 1
        else:
            categories["unresolved"] += 1
    pairs = [r for r in rows if r["prior"]["common"] and r["copy"]["common"]]
    return dict(checks=pin(rows), changed=len(rows), signed_table_pairs=len(pairs), groups=categories,
                printed_adjustments=sum(len(r["links"]) * 2 for r in rows),
                exact_equations=sum(x["exact_sum"] for r in rows for item in r["links"] for x in item["rows"].values()),
                different_signs=Counter(k for r in rows for k in r["opposite"]),
                original_clock_table=sum(bool(r["possible"] and r["links"]) for r in rows),
                original_clock=sum(r["possible"] for r in rows), strategy_input_approved=False, trials_run=0,
                historical_delivery_verified=False, holdout_locked=True)


def report(output=OUTPUT):
    totals = summarize(inspect(output))
    require(totals["checks"] == RESULT, "Changed EPS comparative evidence")
    return totals


if __name__ == "__main__":
    print(json.dumps(report(), sort_keys=True))
