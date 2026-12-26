"""Bind two sign reversals to the signed amounts in issuer filings, without substituting comparative dates."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.capture_cn_prior_balances import AREA
from scripts.capture_cn_prior_documents import PAPERS, YEARS
from scripts.capture_cn_statement_versions import EXTRA
from scripts.cn_prior_sample import PRIOR, open_register
from scripts.cn_prior_text import cached
from scripts.cn_public_reports import resolve
from scripts.report_cn_correction_evidence import amount, pin
from scripts.report_cn_prior_annual_matches import PROOFS as ANNUAL_PROOFS
from scripts.report_cn_prior_inventory import retained
from scripts.report_cn_prior_matches import PROOFS
from scripts.report_cn_prior_minority import OPPOSITE
from scripts.report_cn_prior_minority_pages import SOURCES, clean, triple
from scripts.report_cn_prior_sources import active
from scripts.report_cn_statement_evidence import require

REGISTER = "8d931356968a19e0e6adeb480790fd7720b8c60881d50f85e91a57e912a58acc"
SHEET = "ed116d92084a286e81b25dd7020f75c2ca3315fb50536073cda344558c27c6bc"
ANNUAL = "finalpage/2013-04-20/62394720.PDF"
INTERIM = "finalpage/2013-08-17/62954257.PDF"
ERROR = "finalpage/2013-08-17/62954264.PDF"
AUDIT = "finalpage/2013-08-17/62954704.PDF"
SUPPORT = {
    ANNUAL: "c93f81fa2a121cbbc0305f4e0fb751fbd957299212da4c9df716257dde48071b",
    INTERIM: "9630c923efd4b9a2a2b23a7f8b7de7b64864f6b3763c1b9e1f98cf230b328797",
    ERROR: "6d5a1d059cbd416a16d25bcc9e9256a73df2601abcce945252c975b326021d94",
    AUDIT: "af8d8e0cc6a90531eacc13b884207d31acfaee79eb90e67e1bc6b488d2635bcc",
}
# Page 3 in the dated scan. Keep the visual transcription separate from the text readers.
MANUAL = [[1399195187, 277943648, 1677138835], [2047488294, -277943648, 1769544646]]


def half(text):
    require("\u4f1a\u8ba1\u653f\u7b56\u53d8\u66f4\u8ffd\u6eaf\u8c03\u6574\u7684\u62a5\u8868\u9879\u76ee" in text and "\u5c11\u6570\u80a1\u4e1c\u5206\u62c5" in text and
            "\u4e0a\u5e74\u540c\u671f\u6570\u5355\u4f4d:\u5143\u9879\u76ee\u8c03\u6574\u91d1\u989d\u5f52\u5c5e\u4e8e\u6bcd\u516c\u53f8\u6240\u6709\u8005\u6743\u76ca\u7684\u51c0\u5229\u6da61,315,128.69\u5c11\u6570\u80a1\u4e1c\u635f\u76ca-1,315,128.69" in text
            and "\u5f52\u5c5e\u4e8e\u6bcd\u516c\u53f8\u6240\u6709\u8005\u6743\u76ca\u5408\u8ba111,635,665.30\u5c11\u6570\u80a1\u4e1c\u6743\u76ca-11,635,665.30" in text,
            "Changed half-year disclosure or amount direction")
    return 131512869


def control(first, scan, increment, check):
    require(len(first) == 3 and len(scan) == 2 and all(len(r) == 3 for r in scan),
            "Need two holder groups and three adjustment columns")
    require(first[1:] == [r[0] for r in scan] and all(a + b == c for a, b, c in scan)
            and scan[0][1] == -scan[1][1] and first[0] == sum(r[2] for r in scan),
            "Different original or non-offsetting adjustment")
    require(increment == check["implied_half"] and increment + check["september_quarter"] == check["cumulative"],
            "Different cumulative adjustment")
    return dict(annual=scan[0][1], half=increment, quarter=check["september_quarter"],
                cumulative=check["cumulative"], implied_last=scan[0][1] - check["cumulative"])


def server(base, cache, checks):
    documents, by_path = {}, {}
    for path, expected in SUPPORT.items():
        file, source = resolve(path, retained(base))
        require(source == expected, "Different public evidence")
        contents, reading = cached(file, source, cache / ("annual" if path == ANNUAL else "minority"))
        require(not any(contents["issues"].values()), "Incomplete supplemental disclosure")
        documents[path] = contents["pages"]
        by_path[path] = [source, reading]
    outcomes = []
    for lib in ("pdfium", "pypdf"):
        amount_set = triple(clean(documents[ANNUAL][lib][67]), 2)[0]
        delta = half(clean(documents[INTERIM][lib][68]))
        error = clean(documents[ERROR][lib][1])
        require("\u8c03\u589e2013\u5e74\u5e74\u521d\u957f\u671f\u80a1\u6743\u6295\u8d443,194,811.00\u5143" in error and
                "\u8c03\u589e2013\u5e74\u5e74\u521d\u76c8\u4f59\u516c\u79ef319,481.10\u5143,\u8c03\u589e2013\u5e74\u5e74\u521d\u672a\u5206\u914d\u5229\u6da62,875,329.90\u5143" in error,
                "Unconfirmed separate annual balance adjustment")
        require(len(documents[AUDIT][lib]) == 9, "Unexpected supplementary report")
        outcomes.append(control(amount_set, MANUAL, delta, checks))
    require(outcomes[0] == outcomes[1], "Different statement checks")
    return by_path, outcomes[0]


def verified(base):
    page = open_register(base / AREA / "pages", SHEET)
    require(page["readings"].keys() == SOURCES.keys(), "Different document review")
    for folder, proof in ((PAPERS, PROOFS), (YEARS, ANNUAL_PROOFS)):
        key, _, ledger = proof["quantitative"]
        data = open_register(base / folder / "readings", key)
        require(pin(data["ledger"]) == ledger, "Changed chain of issuer files")
        for name, (symbol, period, original) in SOURCES.items():
            if (period.endswith("1231")) != (folder == YEARS):
                continue
            record, check = data["records"][name], page["readings"][name]
            require(check["digest"] == original == data["ledger"][name][0] == record["source"] and
                    record["period"] == period and record["code"] == symbol and check["text"] == record["proof"],
                    "Changed native statement or issuer")
    return page


def report(base, cache, save=False):
    page = verified(base)
    receipts, delta = server(base, cache, page["checked"])
    from_supplier = open_register(base / AREA / "review", REGISTER)
    original = open_register(base / EXTRA.name / "review", PRIOR)
    before = {tuple(r["item"]): r for r in original["records"]}
    keep = [r for r in from_supplier["records"] if r["opposite"]]
    require(pin([r["item"] for r in keep]) == OPPOSITE and len(keep) == 12, "Different opposite-sign register")
    for r in keep:
        key = r["item"]
        reference = before[tuple(key)]
        code = key[0][:6]
        day = [p[10:20].replace("-", "") for term in (key[1], key[8]) for p, (s, t, _) in SOURCES.items()
               if (s, t) == (code, term)]
        prior = page["paired"][code + "/" + key[1]][0]
        current, comparative = page["paired"][code + "/" + key[8]]
        require(day == [key[2], key[4]] and key[4] == key[9] < key[6] and
                r["prior"] == prior and r["later"] == comparative and
                current[1] == active(reference["current"][-1])[1], "Different result on original dates")
        annual = [(date, token) for date, token, *_ in map(active, reference["intervening"])]
        if code == "600249":
            require(annual == [("20130420", amount(MANUAL[0][0])), ("20130817", amount(MANUAL[0][2]))]
                    and r["delta"] == amount(delta["cumulative"]) and not r["swapped"],
                    "Annual comparison did not follow the separate dated adjustment")
        else:
            require(code == "000912" and annual == [("20160301", amount(1827141167))] and r["swapped"],
                    "Earlier annual amount changed")
    packet = dict(register=REGISTER, public=SHEET, server=receipts, summary=page["checked"], deltas=delta,
                  controls=[r["item"] for r in keep], manual_page=3, manual_values=MANUAL,
                  strategy_input_approved=False, returns_examined=False, holdout_locked=True)
    if save:
        persist(base / AREA / "pages", packet)
    return dict(proof=pin(packet), counts=Counter(r["item"][0][:6] for r in keep), public_adjustment=delta,
                manual_scan=True, strategy_input_approved=False, returns_examined=False, holdout_locked=True)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--cache", type=Path, required=True)
    cli.add_argument("--save", action="store_true")
    args = cli.parse_args()
    print(json.dumps(report(args.base, args.cache, args.save), sort_keys=True))
