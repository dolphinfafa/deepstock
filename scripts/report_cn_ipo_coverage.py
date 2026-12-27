"""Verify what the public Sinovel IPO record can establish before the later 2011 comparison."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re

from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_listing_notices import receipt
from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.cn_document_ocr import page_rows, register
from scripts.cn_listing_directory import window
from scripts.cn_missing_earnings import MISSING, ORGS, pin, population, require
from scripts.cn_prior_text import cached
from scripts.report_cn_interim_comparisons import norm
from scripts.report_cn_turnover_suspensions import SAFETY

ISSUER = "601558"
DIRECTORY = "a158528c89d143e90665b4a59b360adbf75d519ed030886fc0deda85fbb4f69e"
RECEIPTS = "3385facadc1533e9e4a208e92d6533a0f6f0a6bfec0db1b7c81fa9ec5c14d05a"
PDFS = "94f2a11ebf1ab86726cc58d72627d374ffc0daf830b72106ce1bcaa5ec29f17a"
OCR = "7f5464c02f0dcd21b1a1fb08744de830cb32adf831670ba2cf68b047aaaf1ac6"
LISTING, PROSPECTUS, AUDIT = "58892130", "58892131", "58821424"
DOCUMENTS = {
    LISTING: ("20110112", 16, "239b94990a8e70aeec7b4e72cf2ec2a3fdbc107fbb5c4b8f3d99eaea57eeb4e3"),
    PROSPECTUS: ("20110112", 330, "1cc89243d1c2a216f042b62c2e33a9bb602e665b4c1933ca7a399c058716215b"),
    AUDIT: ("20101224", 93, "23f3a510f21661ff833c0ae25dc23837eae641c277bb31523d4d8929052dd79a"),
}
SCANS = [*range(2, 21), *range(89, 94)]
VISUAL = {2: "index", 3: "audited_scope", 4: "opinion", 7: "consolidated", 15: "standalone"}
SEPTEMBER = re.compile(r"2010(?:[\u5e74./\-]0?9(?:\u6708|[./\-]30)|[\u5e74./\-]0?1\u6708?(?:1\u65e5)?[\u81f3\u5230\-\u2014~]+0?9\u6708|"
                       r"\u5e74[\u7b2c\u524d\u4e091]{0,2}[3\u4e09]?\u5b63|\u5e74(?:\u524d9|\u524d\u4e09\u4e2a|\u524d\u4e5d\u4e2a)\u6708|0930)")


def originals(base, orgs):
    root = base / MISSING / "ipo"
    require(pin(orgs) == ORGS and not (root / "refused.json").exists(), "Different issuer or earlier refusal")
    rows, refs, n = window(root, ISSUER, orgs[ISSUER], "20101001", "20110331", None)
    require(n == 28 and len(refs) == 1 and pin(rows) == DIRECTORY and pin(refs) == RECEIPTS,
            "Different unfiltered historical listing")
    files, stamps = {}, {}
    for row in rows:
        key = Path(row[1]).stem
        if key not in DOCUMENTS:
            continue
        require(key not in files and row[0] == ISSUER and row[6:8] == [DOCUMENTS[key][0], "dated"],
                "Wrong filing or publication date")
        files[key], stamps[key] = receipt(root, row[1], [row[0], row[6], row[4]], "pdf")
    require(set(files) == DOCUMENTS.keys() and pin(stamps) == PDFS
            and sum(v[2] for v in stamps.values()) == 27694391 < 27 * 2**20, "Missing public original")
    return root, files, stamps


def headings(pages):
    require("\u4e0a\u5e02\u65f6\u95f4:2011\u5e741\u670813\u65e5" in pages[LISTING][3] and "\u80a1\u7968\u4ee3\u7801:601558" in pages[LISTING][3]
            and "2010\u5e746\u670830\u65e5" in pages[LISTING][10], "Wrong listing or reference date")
    p = pages[PROSPECTUS]
    require("2010\u5e741-6\u6708\u30012009\u5e74\u5ea6\u30012008\u5e74\u5ea6\u548c2007\u5e74\u5ea6\u7684\u5408\u5e76\u53ca\u6bcd\u516c\u53f8\u7684\u5229\u6da6\u8868" in p[194]
            and "\u5229\u5b89\u8fbe\u5ba1\u5b57[2010]\u7b2c1288\u53f7" in p[194] and "\u8d22\u52a1\u62a5\u8868\u53ca\u5ba1\u8ba1\u62a5\u544a" in p[194]
            and "(\u4e8c)\u516c\u53f8\u6700\u8fd1\u4e09\u5e74\u53ca\u4e00\u671f\u7684\u8d22\u52a1\u62a5\u544a\u53ca\u5ba1\u8ba1\u62a5\u544a" in p[329], "Wrong audited period")
    # The amounts identify the exact H1 rows inspected on scans 7 and 15. They never supply a Q3 term.
    heading = "\u5229\u6da6\u8868\u5355\u4f4d:\u5143\u9879\u76ee2010\u5e741-6\u67082009\u5e74\u5ea62008\u5e74\u5ea62007\u5e74\u5ea6"
    require("\u5408\u5e76" + heading in p[195] and "\u5f52\u5c5e\u4e8e\u6bcd\u516c\u53f8\u6240\u6709\u8005\u7684\u51c0\u5229\u6da61,273,862,995.65" in p[196]
            and "\u6bcd\u516c\u53f8" + heading in p[198] and "\u56db\u3001\u51c0\u5229\u6da6(\u51c0\u4e8f\u635f\u4ee5\u201c-\u201d\u53f7\u586b\u5217)1,039,187,901.75" in p[198],
            "Consolidated and standalone totals cannot be interchanged")
    require("\u534e\u9510\u98ce\u7535\u79d1\u6280(\u96c6\u56e2)\u80a1\u4efd\u6709\u9650\u516c\u53f8" in pages[AUDIT][0] and "\u9644\u5f55\u4e8c" in pages[AUDIT][0],
            "Wrong audit attachment")


def mentions(pages):
    """Review positive date hits in native text. Missing hits alone cannot establish absence."""
    hits = []
    for key, content in pages.items():
        for i, p in enumerate(content, 1):
            for m in SEPTEMBER.finditer(p):
                if key == PROSPECTUS and i == 65 and p[m.start():].startswith("2010\u5e749\u670820\u65e5,\u5927\u8fde\u88c5\u5907\u5236\u9020\u6295\u8d44"):
                    label = "shareholder"
                elif key == AUDIT and i == 46 and p[m.start() - 16:m.start()].endswith(
                        ("\u94f6\u884c\u627f\u5151\u6c47\u79682010\u5e743\u670831\u65e5", "\u94f6\u884c\u627f\u5151\u6c47\u79682010\u5e743\u670819\u65e5")):
                    label = "bill"
                else:
                    raise ValueError("Review an additional reference to September 2010")
                hits.append([key, i, label])
    return sorted(hits)


def verify(base, *, refresh=False):
    _, _, _, orgs = population(base)
    root, files, stamps = originals(base, orgs)
    values = {"pdfium": {}, "pypdf": {}}
    for key, (_, count, proof) in DOCUMENTS.items():
        packet, observed = cached(files[key], stamps[key][0], root / "readings", refresh=refresh)
        require(observed == proof and not any(packet["issues"].values()), "Changed native reading")
        for reader in values:
            pages = list(map(norm, packet["pages"][reader]))
            require(len(pages) == count and [i for i, p in enumerate(pages, 1) if not p] ==
                    (SCANS if key == AUDIT else []), "Different scanned pages")
            values[reader][key] = pages
    for content in values.values():
        headings(content)
    hits = {k: mentions(v) for k, v in values.items()}
    folder = root / "ocr"
    checked = register(folder, {files[AUDIT].name: files[AUDIT]}, {AUDIT: 93}, {AUDIT: SCANS}, OCR)
    text = {str(i): norm("".join(c[5] for row in page_rows(folder, AUDIT, i) for c in row)) for i in SCANS}
    require(all(text.values()) and "\u5408\u5e76\u5229\u6da6\u8868" in text["7"] and "\u5229\u6da6\u8868" in text["15"],
            "Changed audit scan index")
    return dict(directory=DIRECTORY, receipts=RECEIPTS, pdfs=PDFS,
                files={k: list(v) for k, v in DOCUMENTS.items()}, ocr=checked, ocr_text=pin(text),
                visual={str(i): v for i, v in VISUAL.items()}, mentions=hits, listing="20110113",
                audited_end="20100630", unit="yuan", prior_term_found=False, comparative="20111031", **SAFETY)


def report(base, *, save=False, refresh=False):
    packet = verify(base, refresh=refresh)
    if save:
        require(persist(base / MISSING / "ipo_check", packet) == pin(packet), "Changed IPO evidence")
    return dict(proof=pin(packet), pages=sum(r[1] for r in DOCUMENTS.values()), scanned=len(SCANS),
                visual=len(VISUAL), hits=packet["mentions"], prior_term_found=packet["prior_term_found"], **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    cli.add_argument("--refresh", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
