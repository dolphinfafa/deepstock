"""Check supplementary annual dates, inactive provider aliases and an unrounded comparative conflict."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from decimal import Decimal
import gzip
from hashlib import sha256
import json
from pathlib import Path

from deepstock.data.cn_panel import Archive, Request
from deepstock.research.portfolio.adapters.cn import CODE_CHANGES
from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.capture_cn_statement_versions import EXTRA, records, request
from scripts.cn_issuer_directory import catalog, inspect
from scripts.cn_public_reports import collect, resolve
from scripts.report_cn_comparative_alerts import FRACTION
from scripts.report_cn_correction_evidence import pin, values
from scripts.report_cn_historical_disclosures import ADDITIONS
from scripts.report_cn_interim_comparisons import (
    ANNUALS, check_entry, extract, full_report, naming, norm, parent, pinned,
)
from scripts.report_cn_statement_evidence import require
from scripts.report_cn_vintage_bridge import EVIDENCE

LATE = "cn-late-evidence-20261226"
ALIAS = "cn-former-codes-20261226"
CLAIMS = "785eb4206f0619a4166ad5b972271bfd22a91c3828495073065e2e9a0b850805"
DIRECTORY = "3dcf3430df06ef1e51d43c0f613e619f4be831e3c07d1773da481d813dc74e3f"
PAGES = "d6dc0eec0677b873fbe5819582ef5689a0d947efd57b06d21984b68dc1beaae9"
INVENTORY = "56d9a38840f93c9133ab24f4de50ec293a57758702ec40083eb7d6faa1008f98"
EMPTY = "6b047965865db4eeadc4064e380d48cb8413d21d05301012d406ad25684473d0"
PATH = "finalpage/2017-04-28/1203415949.PDF"


def annual_dates(code, issued, months, rows):
    dates, summaries, selected = [], [], []
    for r in rows:
        day = check_entry(r[:4], code)
        title = norm(r[2])
        if full_report(title, "20191231"):
            dates.append(day)
        elif "\u6458\u8981" in title and full_report(title.replace("\u6458\u8981", ""), "20191231"):
            summaries.append(day)
        else:
            continue
        selected.append(r[:4])
    require(dates and summaries and min(dates) == min(summaries) == issued,
            "Full report and summary do not confirm the initial provider date")
    require(months and len(months) == len(set(months)) and all("20200101" <= d <= issued for d in months),
            "Unexplained earlier publication")
    return min(dates), selected


def annual_review(target, evidence, additions):
    root = target.parent / LATE
    claims = pinned(target / "review" / (CLAIMS + ".json"), CLAIMS)
    directory = catalog(root)
    dates, selection, versions = {}, [], Counter()
    original = pinned(root / ("late-" + DIRECTORY + ".json"), DIRECTORY)
    mapped, full, receipts = {}, {}, {}
    identities = defaultdict(set)
    for day in sorted({r[-1] for r in claims}):
        rows, pages = inspect(directory, "", day, day, ANNUALS)
        receipts.update(pages)
        mapped[day] = [[*r[:4], r[5]] for r in rows]
        for r in rows:
            identities[day, r[0]].add(r[5])
    for issuer, p, months, issued in claims:
        code = issuer[:6]
        require(p == "20191231" and code not in full, "Wrong annual scope")
        rows, pages = inspect(directory, code, "20200101", "20201231", ANNUALS)
        receipts.update(pages)
        require(len(identities[issued, code]) == 1 and {r[5] for r in rows} == identities[issued, code],
                "Wrong historical issuer")
        full[code] = [r[:4] for r in rows]
        dates[issuer], chosen = annual_dates(code, issued, months, rows)
        require(all([*r[:4], r[5]] in mapped[issued] for r in rows if r[:4] in chosen and
                    check_entry(r[:4], code) == issued), "Initial disclosure does not appear on its own date")
        selection.extend(r[1] for r in chosen)
        versions.update(naming(r) for r in chosen)
    require([full, mapped] == original and pin(receipts) == PAGES, "Supplementary annual directory changed")
    paths = sorted(set(selection)) + [PATH]
    require(collect(paths, root, [evidence, additions], "late-2019") == INVENTORY, "Changed annual documents")
    timing = Counter("same_day" if d == day else "later" for _, _, months, day in claims for d in months)
    return dates, dict(issuers=len(dates), timing=timing, titles=versions, pages=len(receipts),
                       reports=len(paths) - 1, inventory=INVENTORY, directory=DIRECTORY, claims=CLAIMS)


def former_codes(root):
    store = Archive(root)
    checked = {}
    for code in sorted(CODE_CHANGES):
        for kind in ("1", "5", "4"):
            req = Request("income", dict(ts_code=code, start_date="20100101", end_date="20201231", report_type=kind))
            data, version = records(store, req, offline=True)
            require(not data, "Unexpected earlier-code data")
            checked[req.key] = version
    expected = dict(versions=checked, sha256=EMPTY, strategy_input_approved=False)
    require(pin(checked) == EMPTY and json.loads((root / "observations.json").read_bytes()) == expected,
            "Earlier-code capture changed")
    return dict(requests=len(checked), rows=0, versions=EMPTY)


def precision_page(pages):
    cover = norm(pages[0])
    require("\u516c\u53f8\u4ee3\u7801:600848" in cover and "2017\u5e74\u7b2c\u4e00\u5b63\u5ea6\u62a5\u544a" in cover, "Wrong issuer or period")
    lines = pages[2].splitlines()
    require("\u5355\u4f4d:\u5143\u5e01\u79cd:\u4eba\u6c11\u5e01" in norm(lines[30]) and "\u5e74\u521d\u81f3\u62a5\u544a\u671f\u672b\u8c03\u6574\u540e\u8c03\u6574\u524d" in norm(lines[45])
            and parent(lines, 48), "Unverified headings or scale")
    amounts = list(values(lines[48]))
    require(len(amounts) == 4 and amounts[:3] == [5599009552, 308090620, 330245991], "Changed parent amounts")
    return amounts[:3]


def precision(source, target, evidence, additions):
    file, digest = resolve(PATH, [evidence, additions, target.parent / LATE])
    current, adjusted, prior = precision_page(extract(file))
    base, first = Archive(source).read(Request("income", dict(
        ts_code="600848.SH", start_date="20100101", end_date="20201231")))
    require(first == "093e6197a1e2d44d7d104e9d9209074ca7a681a753cf70315d0a1de4b93f369e", "Changed original")
    for p, day, amount in [("20160331", "20160428", prior), ("20170331", "20170428", current)]:
        rows = [r for r in base if r["end_date"] == p and r["f_ann_date"] == day]
        require(len(rows) == 1 and Decimal(str(rows[0]["n_income_attr_p"])) * 100 == amount,
                "Previous release and original amount differ")
    req = request("600848.SH", "4")
    _, second = records(Archive(target), req, offline=True)
    require(second == "7fd776db90f4f571173ad47e29ff07026f46e31a9c935fd174217a3337e41f21", "Changed comparative")
    raw = gzip.decompress((target / "native" / "income" / (req.key + ".json.gz")).read_bytes())
    native = json.loads(raw, parse_float=Decimal)["data"]
    data = [dict(zip(native["fields"], row, strict=True)) for row in native["items"]]
    two = [Decimal(r["n_income_attr_p"]) for r in data if r["end_date"] == "20160331"
           and r["f_ann_date"] == "20170428"]
    require(len(two) == 2 and sum(v * 100 == adjusted for v in two) == 1 and
            [sha256(str(v).encode()).hexdigest() for v in two if v * 100 != adjusted] == [FRACTION],
            "Unverified sub-fen conflict")
    return dict(original=True, adjusted=True, conflicting=True, rounded=False, page=3, document=digest)


def report(base):
    target, evidence, additions = (base / r.name for r in (EXTRA, EVIDENCE, ADDITIONS))
    _, annual = annual_review(target, evidence, additions)
    return dict(annual=annual, alias=former_codes(base / ALIAS),
                precision=precision(base / DEFAULT.name, target, evidence, additions),
                strategy_input_approved=False, holdout_locked=True, outcomes_examined=False)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    print(json.dumps(report(cli.parse_args().base), sort_keys=True))
