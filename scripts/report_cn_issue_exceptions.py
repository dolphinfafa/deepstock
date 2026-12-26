"""Verify disputed prelisting columns and dated issuer notices without changing trading states."""
from __future__ import annotations

import argparse
from decimal import Decimal, ROUND_HALF_UP
import gzip
import json
from pathlib import Path

from scripts.audit_cn_statement_timeline import amount_token, persist
from scripts.capture_cn_panel_inputs import DEFAULT, reference, requests_for
from scripts.capture_cn_statement_versions import EXTRA
from scripts.cn_public_reports import resolve
from scripts.report_cn_correction_evidence import amount, pin, values
from scripts.report_cn_interim_comparisons import check_entry, extract, norm
from scripts.report_cn_issue_directory import ISSUES, PRIOR, report as inventory, reuse, selection
from scripts.report_cn_prelisting import Archive, ISSUER_SHA, verified_manifests
from scripts.report_cn_statement_evidence import require

EXCEPTION_SHA = "0be053d68bac44e2e23358d43bf49c52d0421d532862a9b87474fdd11d1574d8"
PRIOR_LINE = {
    "002607": ("59790151", 13, 25, "20100630", "\u5355\u4f4d:\u4eba\u6c11\u5e01\u5143"),
    "002640": ("60293213", 12, 19, "20100930", "\u5355\u4f4d:\u5143"),
    "002807": ("1202667165", 18, 35, "20150630", "(\u5143)"),
    "603579": ("1203002268", 22, 16, "20150930", "\u5355\u4f4d:\u4e07\u5143"),
}


def original_amounts(base):
    packet = json.loads(gzip.decompress((base / EXTRA.name / "exceptions" / (EXCEPTION_SHA + ".json.gz")).read_bytes()))
    require(pin(packet) == EXCEPTION_SHA and packet["source"] == ISSUER_SHA, "Changed prelisting exceptions")
    root = base / DEFAULT.name
    archive = Archive(root)
    days, names, refs = reference(archive, "development")
    versions, pins = verified_manifests(root, "development", ["issuers"], days, names, refs)
    require(pins["issuers"]["versions_sha256"] == ISSUER_SHA, "Changed original history")
    result = {}
    for req in requests_for("issuers", "development", days, names):
        if req.api != "income" or req.params["ts_code"][:6] not in PRIOR:
            continue
        c = req.params["ts_code"][:6]
        series, version = archive.read(req)
        require(versions[req.key] == version and c not in result, "Unverified income version")
        keys = [r for r in packet["records"] if r["code"] == req.params["ts_code"]]
        require(len(keys) == 1 and keys[0]["first"] == PRIOR[c] and keys[0]["group"] == "multiple"
                and keys[0]["period"] == PRIOR_LINE[c][3], "Different prelisting key")
        key = keys[0]
        rows = [r for r in series if str(r["report_type"]) == "1" and r.get("f_ann_date") == key["publication"]
                and r["end_date"] == key["period"]]
        readings = {str(r["update_flag"]): r["n_income_attr_p"] for r in rows}
        require(len(rows) == 2 and set(readings) == {"0", "1"}
                and sorted(map(amount_token, readings.values())) == key["tokens"], "Different competing values")
        result[c] = (key, readings)
    require(set(result) == set(PRIOR), "Incomplete prior issuer set")
    return result


def compare_printed(readings, signed, *, scaled):
    """In ten-thousand yuan, one cent of display is one hundred yuan."""
    if scaled:
        return sorted(k for k, x in readings.items() if Decimal(str(x)).scaleb(-2).quantize(
            Decimal("1"), rounding=ROUND_HALF_UP) == signed)
    return sorted(k for k, x in readings.items() if amount_token(x) == amount(signed))


def previous(page, c, *, quarter=False):
    _, _, n, period, currency = PRIOR_LINE[c]
    if quarter:
        require(c == "002640", "Wrong quarterly control")
        n = 31
    lines = page.splitlines()
    row = lines[n - 1]
    columns = list(values(row))
    label = "\u5f52\u5c5e\u4e8e\u6bcd\u516c\u53f8\u6240\u6709\u8005\u7684\u51c0\u5229\u6da6" if c == "603579" else "\u5f52\u5c5e\u4e8e\u53d1\u884c\u4eba\u80a1\u4e1c\u7684\u51c0\u5229\u6da6"
    header = norm("".join(lines[n - 9:n - 1])).replace("\u2014", "-")
    year = int(period[:4])
    span = str(7 if quarter else 1) + "-" + str(int(period[4:6])) + "\u6708"
    dates = "\u9879\u76ee" + str(year + 1) + "\u5e74" + span + str(year) + "\u5e74" + span
    require(dates in header and len(columns) == 2, "Wrong duration or prior amount columns")
    if c == "002807":
        require(norm(lines[n-2]).startswith(label) and norm(lines[n]) == currency, "Wrong split parent row")
    else:
        require(norm(row).startswith(label) and currency in norm("".join(lines[:n-1])), "Wrong category or units")
    return columns[1]


def prior_reading(c, document, key, readings):
    doc, n, number, period, _ = PRIOR_LINE[c]
    page = document["pages"][n - 1]
    signed = previous(page, c)
    scaled = c == "603579"
    differs = "2009\u5e74\u524d\u4e09\u5b63\u5ea6" in norm(page)
    require(differs == (c == "002607") and document["code"] == c and document["day"] < PRIOR[c]
            and key["publication"] <= document["day"], "Unexpected prior filing chronology or title")
    other = compare_printed(readings, previous(page, c, quarter=True), scaled=False) if c == "002640" else None
    return dict(code=c, original=key["publication"], publication=document["day"], period=period, path=doc,
                page=n, line=number, paper=document["digest"], later=document["day"] > key["publication"],
                title_conflict=differs, scale=10000 if scaled else 1, value_token=amount(signed),
                matching_flags=compare_printed(readings, signed, scaled=scaled), quarter_control_flags=other)


# One-based PDF page numbers and dated clauses checked on the selected, immutable pages.
NOTICES = {
    "57561077": ("600898", 3, "meeting_plan", ["\u4f1a\u8bae\u65f6\u95f4:2010\u5e742\u670826\u65e5\u4e0a\u53489:30"]),
    "57633046": ("600898", 1, "meeting", ["\u53ec\u5f00\u65f6\u95f4:2010\u5e742\u670826\u65e5"]),
    "1202316080": ("600656", 1, "last_session", ["5\u670811\u65e5", "\u9000\u5e02\u6574\u7406\u671f\u4ea4\u6613\u7684\u6700\u540e\u4e00\u4e2a\u4ea4\u6613\u65e5"]),
    "1202317888": ("600656", 1, "ended", ["\u622a\u6b622016\u5e745\u670811\u65e5", "\u9000\u5e02\u6574\u7406\u671f\u5df2\u7ed3\u675f", "2016\u5e745\u670813\u65e5\u88ab\u4e0a\u6d77\u8bc1\u5238\u4ea4\u6613\u6240\u4e88\u4ee5\u6458\u724c"]),
    "1208149410": ("600610", 1, "resumption", ["2020\u5e748\u670817\u65e5", "\u590d\u724c\u9996\u65e5\u4e0d\u8bbe\u6da8\u8dcc\u5e45\u9650\u5236"]),
    "1208182631": ("600610", 1, "reminder", ["2020\u5e748\u670817\u65e5", "\u590d\u724c\u9996\u65e5\u4e0d\u8bbe\u6da8\u8dcc\u5e45\u9650\u5236"]),
    "1208902001": ("000995", 1, "updated_resumption", ["2020\u5e7412\u670816\u65e5", "\u516c\u53f8A\u80a1\u80a1\u7968\u4ea4\u6613\u4e0d\u8bbe\u6da8\u8dcc\u5e45\u9650\u5236"]),
    "1208911778": ("000995", 1, "reminder", ["2020\u5e7412\u670816\u65e5)\u4e0d\u5b9e\u884c\u4ef7\u683c\u6da8\u8dcc\u5e45\u9650\u5236", "2020\u5e7412\u670817\u65e5)\u8d77,\u65e5\u6da8\u8dcc\u5e45\u9650\u5236\u4e3a10%"]),
    "1206282893": ("600401", 1, "delisting", ["2019\u5e745\u670827\u65e5\u8fdb\u5165\u9000\u5e02\u6574\u7406\u671f\u4ea4\u6613", "\u6da8\u8dcc\u5e45\u9650\u5236:10%"]),
    "1206306632": ("600401", 1, "reminder", ["2019\u5e745\u670827\u65e5", "\u6da8\u8dcc\u5e45\u9650\u5236:10%"]),
    "1208638220": ("000939", 1, "delisting", ["2020\u5e7411\u67085\u65e5\u8d77\u8fdb\u5165\u9000\u5e02\u6574\u7406\u671f\u4ea4\u6613", "\u6da8\u8dcc\u5e45\u9650\u5236:10%"]),
    "1208691071": ("000939", 2, "reminder", ["2020\u5e7411\u67085\u65e5", "\u6da8\u8dcc\u5e45\u9650\u5236:10%"]),
    "1205714481": ("601975", 1, "relisting", ["2019\u5e741\u67088\u65e5", "\u516c\u53f8\u80a1\u7968\u4ef7\u683c\u4e0d\u8bbe\u6da8\u8dcc\u5e45\u9650\u5236"]),
    "1207904645": ("601399", 1, "relisting", ["2020\u5e746\u67088\u65e5", "\u516c\u53f8\u80a1\u7968\u4ef7\u683c\u4e0d\u8bbe\u6da8\u8dcc\u5e45\u9650\u5236"]),
    "1202668996": ("002807", 1, "holder_supplement", ["\u53d1\u884c\u540e\u4e0a\u5e02\u524d\u7684\u80a1\u4e1c\u603b\u6570", "\u8865\u5145\u62ab\u9732"]),
}


def verify_notice(doc, entry):
    code, n, role, clauses = NOTICES[doc]
    text = norm(entry["pages"][n - 1])
    require(entry["code"] == code and all(x in text for x in clauses), "Changed issuer notice " + doc)
    if doc == "1208902001":
        require("\u66f4\u65b0" in entry["title"], "Wrong resumption version")
    return dict(code=code, page=n, publication=entry["day"], path=doc, role=role,
                paper=entry["digest"], positions=[text.index(x) for x in clauses])


def report(base, *, save=False):
    proof = inventory(base)["inventory"]
    picked = selection(base)[5]
    keys = set(NOTICES) | {v[0] for v in PRIOR_LINE.values()}
    folders = reuse(base) + [base / ISSUES / "listings"]
    documents = {}
    for path, entry in picked.items():
        key = Path(path).stem
        if key in keys:
            require(key not in documents, "Duplicate notice")
            file, digest = resolve(path, folders)
            documents[key] = dict(digest=digest, pages=extract(file), day=check_entry(entry[:4], entry[0]),
                                  code=entry[0], title=norm(entry[2]))
    require(set(documents) == keys, "Missing notice")
    notices = [verify_notice(doc, documents[doc]) for doc in sorted(NOTICES)]
    amounts = original_amounts(base)
    priors = [prior_reading(c, documents[spec[0]], *amounts[c]) for c, spec in sorted(PRIOR_LINE.items())]
    data = dict(inventory=proof, exceptions=EXCEPTION_SHA, previous=priors, notices=notices,
                strategy_input_approved=False, outcomes_examined=False, holdout_locked=True)
    if save:
        persist(base / ISSUES / "exceptions", data)
    return dict(digest=pin(data), prior=[{k: r[k] for k in ("code", "later", "scale", "matching_flags",
                "title_conflict", "quarter_control_flags")} for r in priors],
                notices=len(notices), documents=len(documents), input_changes=0,
                strategy_input_approved=False, outcomes_examined=False, holdout_locked=True)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    args = cli.parse_args()
    print(json.dumps(report(args.base, save=args.save), sort_keys=True))
