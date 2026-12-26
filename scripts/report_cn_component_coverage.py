"""Read dated parent earnings on retained public reports. Write no panel values."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import re

from deepstock.research.portfolio.adapters.cn import exchange_symbol
from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_statement_versions import EXTRA
from scripts.cn_public_reports import collect, resolve
from scripts.report_cn_component_catalog import (
    CASES, DOCUMENTS, INVENTORY, ORDER, PRIMARY, WHOLE, plan, roots,
)
from scripts.report_cn_correction_evidence import amount, pin, values
from scripts.report_cn_interim_comparisons import (
    CNY, NEGATIVE, RANGE, attested_layout, check_entry, extract, headers,
    naming, norm, parent,
)
from scripts.report_cn_statement_evidence import URL, filings, read_revisions, require

EARLY = re.compile(r"\u8c03\u6574\u524d|\u8c03\u6574\u540e|\u91cd\u8ff0\u524d|\u91cd\u8ff0\u540e")
BASE = re.compile(r"\u5408\u5e76(?:\u5e74\u521d(?:\u5230|\u81f3)\u62a5\u544a\u671f\u672b|\u672c\u62a5\u544a\u671f)?\u5229\u6da6\u8868")
UNITS = re.compile(r"\u5355\u4f4d[:(]?(?:\u4eba\u6c11\u5e01)?(?:\u5343|\u4e07|\u767e\u4e07\u5143|\u4ebf)")
CLOSE = re.compile(r"\u5f52\u5c5e|\u6bcd\u516c\u53f8|\u4e0a\u5e02\u516c\u53f8|\u80a1\u4e1c|\u6240\u6709\u8005|\u51c0\u5229|\u5229\u6da6|\u666e\u901a\u80a1")
QUARTER = re.compile(r"(?:7|\u4e03)[-\u81f3~\u2014](?:9|\u4e5d)\u6708|\u672c\u5b63\u5ea6|\u7b2c\u4e09\u5b63\u5ea6\u53d1\u751f\u989d")
START = re.compile(r"\u5e74\u521d(?:\u81f3|\u5230)\u62a5\u544a\u671f(?:\u671f)?\u672b|\u5e74\u521d\u81f3\u672c\u62a5\u544a\u671f\u672b|\u5e74\u521d\u81f3\u62a5\u544a\u671f\u671f\u672b|" + RANGE)


def registered():
    original = filings()
    more = read_revisions(original)
    index = {}
    for r in list(original.values()) + [r for group in more.values() for r in group]:
        path = r["source"].removeprefix(URL)
        require(path not in index, "Repeated source")
        index[path] = r
    return index


def previously_read(entry, period, sha, prior):
    row = prior.get(entry[1])
    if row is None:
        return None
    require(row["symbol"][:6] == entry[0] and row["publication"] == check_entry(entry[:4], entry[0])
            and row["period"] == period and sha == row["document_sha256"], "Different original evidence")
    return dict(basis=row["basis"], token=row["amount_sha256"], pages=[int(row["first_page"]), int(row["second_page"])])


def consolidated(statement, period, size):
    """Use an identifiable current consolidated amount with an explicit unit."""
    if UNITS.search(statement[:215]):
        return None
    attested = attested_layout(statement, period)
    if attested and attested[2] == size:
        return attested[0]
    head = statement[:215]
    if not BASE.search(head) or not CNY.search(head):
        return None
    year = int(period[:4])
    q3 = period.endswith("0930")
    interval = {"0331": "3", "0630": "6", "0930": "9", "1231": "12"}[period[4:]]
    dated = r"\u5e74?1[-\u81f3~\u2014]" + interval + r"\u6708"
    specific = re.search(str(year) + dated + str(year - 1) + dated, head)
    if size == 2:
        if q3 and (not START.search(head) or QUARTER.search(head)):
            return None
        if specific:
            return 0
        if period.endswith("1231") and (re.search("\u672c\u5e74(?:\u91d1\u989d|\u53d1\u751f\u989d|\u7d2f\u8ba1\u6570)?\u4e0a\u5e74", head)
                                       or re.search(fr"{year}\u5e74(?:\u5ea6)?{year - 1}\u5e74(?:\u5ea6)?", head)):
            return 0
        if "\u672c\u671f" in head and ("\u4e0a\u671f" in head or "\u4e0a\u5e74\u540c\u671f" in head):
            return 0
    if q3 and size == 4 and QUARTER.search(head) and START.search(head):
        if head.count("\u672c\u671f") >= 2 and head.count("\u4e0a\u671f") >= 2:
            return 2 if QUARTER.search(head).start() < START.search(head).start() else 0
    return None


def summary_column(near, line, period, size):
    """A YTD and a quarterly number can appear next to each other in September."""
    if not CNY.search(near + norm(line)) or UNITS.search(near[-220:]) or size < 2:
        return None
    year = int(period[:4])
    if period.endswith("1231"):
        if re.search(fr"{year}\u5e74(?:\u5ea6)?{year - 1}\u5e74", near) or ("\u672c\u5e74" in near and "\u4e0a\u5e74" in near):
            return 0
        return None
    if period.endswith("0930"):
        dated = str(year) + "\u5e747-9\u6708" + r"(?:\u6bd4\u4e0a\u5e74\u540c\u671f\u589e\u51cf\(%\))?" + str(year) + "\u5e741-9\u6708"
        if re.search(dated, near):
            return 1 if size == 2 else None
        # A balance-sheet heading referring to the end of the reporting period
        # is not evidence of a third-quarter-only earnings column.
        if re.search("\u5e74\u521d\u81f3\u62a5\u544a\u671f\u672b\u4e0a\u5e74(?:\u5e74)?\u521d\u81f3\u4e0a\u5e74\u62a5\u544a", near):
            return 0 if not QUARTER.search(near[-180:]) else None
        if "\u589e\u51cf" in near and not EARLY.search(near) and size == 2:
            if re.search(r"\u672c\u62a5\u544a\u671f(?!\u672b).{0,50}\u5e74\u521d\u81f3\u62a5\u544a\u671f(?:\u671f)?\u672b", near):
                return 1
        return None
    if ("\u672c\u62a5\u544a\u671f" in near and "\u4e0a\u5e74\u540c\u671f" in near) or re.search("\u5e74\u521d\u81f3\u62a5\u544a\u671f\u672b\u4e0a\u5e74(?:\u5e74)?\u521d\u81f3\u4e0a\u5e74\u62a5\u544a", near):
        return 0
    return None


def parent_row(lines, n):
    """The underlying reader rejects minority interests, deductions, OCI and per-share fields."""
    line = norm(lines[n])
    if NEGATIVE.search(line) or not CLOSE.search(norm("".join(lines[max(0, n - 3):n + 4]))):
        return ""
    return parent(lines, n)


SIMULATED = re.compile(r"\u6a21\u62df|\u5907\u8003|\u5047\u8bbe|\u9884\u8ba1|\u9884\u6d4b|\u6bcd\u516c\u53f8\u5229\u6da6\u8868|proforma", re.IGNORECASE)
SEPARATE = re.compile(r"\u5206\u5b63\u5ea6(?:\u4e3b\u8981\u8d22\u52a1\u6307\u6807|\u4e3b\u8981\u8d22\u52a1\u6570\u636e|\u8d22\u52a1)|\u7b2c\u4e00\u5b63\u5ea6\u7b2c\u4e8c\u5b63\u5ea6\u7b2c\u4e09\u5b63\u5ea6\u7b2c\u56db\u5b63\u5ea6|"
                      r"\u4e00\u5b63\u5ea6\u4e8c\u5b63\u5ea6\u4e09\u5b63\u5ea6\u56db\u5b63\u5ea6|1-3\u6708(?:\u4efd)?\)?\(?4-6\u6708")
EXPLANATION = re.compile(r"(?:\u5343|\u4e07|\u4ebf)\u5143|\u8f83\u4e0a\u5e74|\u4e07\u5143\u5de6\u53f3|\u540c\u6bd4\u589e\u52a0|\u540c\u6bd4\u51cf\u5c11|(?:\u51c0\u5229\u6da6|\u5229\u6da6)\u4e3a[-+0-9]")
BROKEN = re.compile(r"[\u02c9\u00af\ufe63\ufe4f\ufe58\u2015\u2013\u2014]\s*[0-9]")


def structural_check(line, statement, recent):
    """Return exclusions independently of any expected amount or sign."""
    label = norm(line)
    reasons = []
    if EXPLANATION.search(label):
        reasons.append("narrative")
    if BROKEN.search(label) or BROKEN.search(line):
        reasons.append("damaged_sign")
    section = statement[:215]
    reading = recent[-175:]
    return (reasons, bool(SIMULATED.search(section)),
            bool(SEPARATE.search(reading) or SIMULATED.search(reading)))


def reading(pages, period, wanted, *, secondary=False):
    """Keep only hashes and structural locations, including a contrary signed reading."""
    locations, tokens, exclusions = [], set(), []
    for pg, page in enumerate(pages, 1):
        lines = page.splitlines()
        for n, text in enumerate(lines):
            if "." not in text and not (secondary and "." in norm(text)):
                continue
            numbers = [amount(x) for x in values(text)]
            if not numbers:
                continue
            tokens.update(wanted.intersection(numbers))
            style = parent_row(lines, n)
            if not style:
                continue
            h, _ = headers(pages, pg, n + 1)
            near = norm("".join(lines[max(0, n - 42):n]))
            col = consolidated(h, period, len(numbers))
            kind = "consolidated"
            if col is None and pg <= 18:
                col = summary_column(near, text, period, len(numbers))
                kind = "summary"
            if secondary:
                reasons, simulated, separate = structural_check(text, h, near)
                if kind == "consolidated" and simulated:
                    reasons.append("nonstatutory")
                if kind == "summary" and separate:
                    reasons.append("breakdown_or_simulation")
                if reasons:
                    exclusions.append([pg, n + 1, kind, col, reasons])
                    continue
            which = [j for j, a in enumerate(numbers) if a in wanted]
            if col is None and not which:
                continue
            picked = numbers[col] if col is not None else None
            locations.append([pg, n + 1, style, kind if picked else "label", col, picked,
                              [[i, numbers[i]] for i in which]])
    return dict(locations=locations, tokens=sorted(tokens), pages=len(pages),
                extracted=any(bool(norm(t)) for t in pages), **({"excluded": exclusions} if secondary else {}))


def evidence_class(record, expected):
    """Require a correct column plus a second labelled page. Keep contrary amounts separate."""
    prior = record.get("earlier")
    if prior is not None:
        if not prior["token"]:
            return "previous_unresolved"
        return "verified_register" if prior["token"] == expected else "previous_difference"
    if not record["extracted"]:
        return "no_text"
    loc = record["locations"]
    firm = {x[0] for x in loc if x[5] == expected}
    supporting = {x[0] for x in loc if any(v == expected for _, v in x[6])}
    contrary = {x[5] for x in loc if x[5] and x[5] != expected}
    if contrary:
        return "column_conflict" if firm else "other_column_value"
    layouts = {x[3] for x in loc if x[5] == expected}
    if len(firm) >= 2 and layouts == {"summary", "consolidated"}:
        return "two_columns"
    if firm:
        return "column_and_label" if len(supporting) >= 2 else "one_column"
    if supporting:
        return "labels_only"
    if expected in record["tokens"]:
        return "token_only"
    return "missing"


def path_specs(by_key):
    expected = {}
    for (_, period, _, value), entries in by_key.items():
        for entry in entries:
            k = entry[1]
            expected.setdefault(k, (period, entry, set()))
            require(expected[k][:2] == (period, entry), "Inconsistent report date, title or period")
            expected[k][2].add(value)
    return expected


def scan(base, by_key, *, progress=False):
    ledger = registered()
    stores = roots(base) + [base / DOCUMENTS]
    out = {}
    checks = path_specs(by_key)
    read_count = 0
    for path, (period, entry, values_needed) in checks.items():
        found = resolve(path, stores)
        require(found, "Missing dated component report")
        file, sha = found
        earlier = previously_read(entry, period, sha, ledger)
        if earlier is not None:
            record = dict(earlier=earlier)
        else:
            pages = extract(file)
            record = reading(pages, period, values_needed)
            record["code_on_opening_pages"] = entry[0] in norm("".join(pages[:10]))
            read_count += 1
        out[path] = dict(record, period=period, digest=sha, date=check_entry(entry[:4], entry[0]))
        if progress and len(out) % 100 == 0:
            print(json.dumps(dict(read=len(out), extracted=read_count)), flush=True)
    return out


HIGH = ("verified_register", "two_columns", "column_and_label")
FIELD = (*HIGH, "one_column")
CONFLICT = ("previous_difference", "other_column_value", "column_conflict")


def check_term(entries, stamp, value, cutoff, documents):
    require(stamp < cutoff, "A filing on or after the decision cannot be used")
    visible = []
    for r in entries:
        actual = check_entry(r[:4], r[0])
        if actual >= cutoff:
            continue
        found = documents[r[1]]
        require(found["date"] == actual, "Different publication dates")
        visible.append([actual, naming(r), evidence_class(found, value), r[1]])
    exact = [r for r in visible if r[0] == stamp]
    notes = set()
    if not exact:
        notes.add("date_missing")
    if len(exact) > 1:
        notes.add("same_day_titles")
    if any(r[0] < stamp for r in visible):
        notes.add("earlier_copy")
    newer = [r for r in visible if r[0] > stamp]
    if newer:
        notes.add("newer_copy")
    for d, label, tag, _ in visible:
        if label != "unmarked":
            notes.add(label)
        if tag in CONFLICT:
            notes.add("different_version")
        if d == stamp and tag not in HIGH:
            notes.add(tag)
    exact_class = exact[0][2] if len(exact) == 1 else ("multiple" if exact else "no_date")
    require(bool(notes) or (len(exact) == len(visible) == 1 and exact_class in HIGH), "Incomplete term evidence")
    return dict(evidence=exact_class, issues=sorted(notes), releases=visible)


def observation(row, by_key, documents):
    parts, notes = {}, set()
    for role, p, d, token, source, _ in row["terms"]:
        require(role not in parts and p < d < row["cut"], "Unverified component key")
        if source == "prior_comparison":
            require(row["c"] == "601558.SH" and p == "20100930" and d == "20111031" and role == "interim",
                    "Unexpected indirect comparison")
            finding = dict(evidence="prior_comparison", issues=["prior_comparison"], releases=[])
        else:
            code = exchange_symbol(row["c"], d)[:6]
            finding = check_term(by_key[code, p, d, token], d, token, row["cut"], documents)
        parts[role] = dict(period=p, stamp=d, token=token, **finding)
        notes.update(finding["issues"])
    require(parts.keys() == {"annual", "interim", "current"} and row["trailing_sha256"],
            "Expected three terms and independent arithmetic")
    notes.update(row["warnings"])
    strict = not notes
    return dict(c=row["c"], cut=row["cut"], cohort=row["category"], signed=row["trailing_sha256"],
                issues=sorted(notes), complete=strict, parts=parts)


def measure(rows):
    totals = {}
    for key in CASES:
        cases = [x for x in rows if x["cohort"] == key]
        complete = [x for x in cases if x["complete"]]
        coverage = Counter()
        warnings = Counter()
        by_role = defaultdict(Counter)
        for r in cases:
            warnings.update(r["issues"])
            classes = set()
            for role, part in r["parts"].items():
                tag = part["evidence"]
                by_role[role][tag] += 1
                classes.add(tag)
            coverage["dated_field"] += int(classes <= set(FIELD))
            coverage["second_location"] += int(classes <= set(HIGH))
            if r["complete"]:
                coverage["both_columns_or_register"] += int("column_and_label" not in classes)
                coverage["complete"] += 1
            coverage["only_second_missing"] += int(set(r["issues"]) == {"one_column"})
        totals[key] = dict(months=len(cases), issuers=len({x["c"] for x in cases}), flags=warnings,
                           checks=coverage, by_role=by_role, complete_issuers=len({x["c"] for x in complete}))
    return totals


def report(base, *, save=False, progress=False):
    counts, rows, by_key, entries = plan(base)
    inventory = collect(list(entries), base / DOCUMENTS, roots(base), "components")
    require(counts["order"] == ORDER and inventory == INVENTORY, "Wrong component list or document receipts")
    documents = scan(base, by_key, progress=progress)
    checks = [observation(r, by_key, documents) for r in rows]
    require(len(rows) == len({(r["c"], r["cut"]) for r in checks}) == 4546, "Repeated monthly observation")
    totals = measure(checks)
    bundle = dict(primary=PRIMARY, membership=WHOLE, inventory=inventory, documents=documents, observations=checks,
                  holdout_locked=True, strategy_input_approved=False, outcomes_examined=False)
    if save:
        persist(base / DOCUMENTS / "checks", bundle)
    return dict(cases=totals, reading_sha256=pin(bundle), inventory=inventory, reports=len(documents),
                prior_register=sum("earlier" in row for row in documents.values()),
                printed_code=sum(row.get("code_on_opening_pages", False) for row in documents.values()),
                strategy_input_approved=False, holdout_locked=True, outcomes_examined=False)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=EXTRA.parent)
    cli.add_argument("--save-register", action="store_true")
    cli.add_argument("--progress", action="store_true")
    args = cli.parse_args()
    print(json.dumps(report(args.base, save=args.save_register, progress=args.progress), sort_keys=True))
