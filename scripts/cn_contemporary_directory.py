"""Review strictly earlier identity evidence for interim issuers. No statement amounts."""
from __future__ import annotations

from collections import defaultdict
from datetime import date, timedelta
import re

from scripts.cn_issuer_directory import catalog, inspect
from scripts.cn_public_reports import resolve
from scripts.report_cn_component_catalog import DOCUMENTS, roots
from scripts.report_cn_correction_evidence import pin
from scripts.report_cn_interim_comparisons import check_entry, norm
from scripts.report_cn_interim_pages import scope
from scripts.report_cn_layout_review import match, names_index, organizations
from scripts.report_cn_revised_amounts import reviewed
from scripts.report_cn_statement_evidence import require

FOLDER = "cn-contemporary-identity-20261227"
SUBJECTS = "4e228604d8b0b703fc016aa7320c7aac3d9172a3a76e92127d9d802f5134ed2e"
CATEGORIES = "category_ndbg_szsh;category_bndbg_szsh;"


def subjects(base):
    source = reviewed(base)
    _, papers, _ = scope(source["reviewed"])
    identities = source["identities"]
    index = names_index(identities)
    cases = {p: identities[p] for p in papers
             if match(p, "20201231", identities, index)[0] not in {"direct", "earlier"}}
    require(len(cases) == 209 and pin(cases) == SUBJECTS, "Different set of subjects")
    return cases


def start(stamp):
    return max("20100101", (date.fromisoformat(stamp) - timedelta(days=550)).strftime("%Y%m%d"))


def spans(base, cases):
    orgs = organizations(catalog(base / DOCUMENTS))
    stamps = defaultdict(list)
    for row in cases.values():
        require(row["organization"] == orgs[row["code"]], "Unverified issuer in earlier identity review")
        stamps[row["code"]].append(row["day"])
    windows = {}
    for code, days in sorted(stamps.items()):
        left = start(min(days))
        right = (date.fromisoformat(max(days)) - timedelta(days=1)).strftime("%Y%m%d")
        require(left <= right <= "20201231", "Invalid date range")
        windows[code] = (orgs[code], left, right)
    require(len(windows) == 131, "Changed issuer count")
    return windows


RECEIPTS = "dcd9a67a27575e447b2d5faed2e899b1c32e64e5f03a9a08951bd34e742f4674"
HEADING = re.compile(r"(20\d\d)\u5e74?(\u5e74\u5ea6|\u534a\u5e74\u5ea6)\u62a5\u544a(\u6458\u8981)?(\u5168\u6587)?(.*)")


def directory(base, cases):
    windows = spans(base, cases)
    verified = catalog(base / FOLDER)
    records, pages = {}, {}
    for code, (org, first, last) in windows.items():
        rows, proofs = inspect(verified, code, first, last, CATEGORIES)
        require(all(r[5] == org for r in rows), "Wrong organization in identity search")
        records[code] = rows
        pages.update(proofs)
    require(len(verified) == len(windows) and len(pages) == sum(map(len, verified.values()))
            and pin(pages) == RECEIPTS, "Different identity directory")
    return records


def classify(entry):
    """A full report and a summary are distinct records. Keep every nonstandard suffix as a warning."""
    mark = HEADING.fullmatch(norm(entry[2]))
    if not mark:
        return
    year, form, summary, full, suffix = mark.groups()
    period = year + ("1231" if form == "\u5e74\u5ea6" else "0630")
    return period, "summary" if summary else "full", not suffix and not (summary and full)


def earlier(subject, entries):
    by_class = defaultdict(list)
    lo, hi = start(subject["day"]), subject["day"]
    for entry in entries:
        day = check_entry(entry[:4], subject["code"])
        require(entry[5] == subject["organization"], "Different historical issuer")
        category = classify(entry)
        if not category or not lo <= day < hi:
            continue
        period, role, clean = category
        if period >= day or period == subject["period"]:
            continue
        by_class[period, role].append((day, clean, entry))
    qualified = {}
    warnings = []
    for (period, role), records in sorted(by_class.items()):
        if len(records) != 1 or not records[0][1]:
            warnings.append([period, role, len(records)])
            continue
        stamp, _, item = records[0]
        qualified[period, role] = (stamp, item)
    chosen = []
    for month in ("1231", "0630"):
        latest = max((period for period, _ in qualified if period.endswith(month)), default=None)
        for role in ("summary", "full"):
            if (latest, role) in qualified:
                stamp, entry = qualified[latest, role]
                chosen.append(dict(path=entry[1], code=entry[0], organization=entry[5], kb=entry[4],
                                   period=latest, day=stamp, role=role))
    return dict(chosen=chosen, warnings=warnings)


def plan(base):
    search = subjects(base)
    records = directory(base, search)
    choices, unique = {}, {}
    for path in sorted(search):
        result = earlier(search[path], records[search[path]["code"]])
        choices[path] = result
        for entry in result["chosen"]:
            require(entry["path"] != path and unique.setdefault(entry["path"], entry) == entry,
                    "Ambiguous source for earlier issuer")
    return choices, dict(sorted(unique.items()))


SELECTION = "4ea9f70ac7e36135c799d27cc5eb2dd8ecde3a9a4582b884bf1a764628ed1eb4"
AVAILABLE = "08deba3e9e1f6eea6942282d14ddd9e84c5e5a3124221153054940fd6e0b6c36"
EARLY = "6b19e18d56e0b5cfbcc1bd54915c452ff3c0e4e4d10719da0cb7c9778cc563da"
PICK = "6756eba2f2fa18ca7f2b8b14ce2412dc5acac2a8b6f4f3ef822dc9a583e19717"


def selection(base):
    choices, files = plan(base)
    require(pin(choices) == SELECTION and pin(files) == AVAILABLE, "Different eligible anchor set")
    prior = roots(base) + [base / DOCUMENTS]
    cached = {p for p in files if resolve(p, prior)}
    selected = {p: item for p, item in files.items() if item["role"] == "summary" or p in cached}
    require(pin(sorted(cached)) == EARLY and pin(selected) == PICK and len(selected) == 439 and
            sum(r["kb"] for p, r in selected.items() if p not in cached) == 134231,
            "Changed receipt, request or space budget")
    return choices, files, selected, prior
