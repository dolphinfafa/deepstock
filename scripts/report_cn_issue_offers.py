"""Check only the fixed additional issuer searches and original allocation materials."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import date, timedelta
import json
from pathlib import Path
import re

from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.cn_issuer_directory import catalog, inspect
from scripts.cn_document_ocr import register
from scripts.cn_public_reports import collect, resolve
from scripts.report_cn_correction_evidence import pin
from scripts.report_cn_first_listings import ISSUES
from scripts.report_cn_interim_comparisons import norm
from scripts.report_cn_issue_directory import WITHDRAWN, report as inventory, reuse, selection
from scripts.report_cn_statement_evidence import require

SCANS = {"58159311": 21, "58453931": 14, "58874460": 24, "59038129": 15,
         "59241991": 17, "59529129": 24, "59528860": 20, "59883385": 16, "61747610": 34, "63526552": 40}
OCR_PROOF = "6348da246ff6aeda7b17ceb3be1f4b29581bc43e1caed91e6abbc08579400a60"
SECOND = {**SCANS, "58882934": 13, "59494292": 14, "59510083": 6}
SECOND_PROOF = "c64c95c7e94817753c12be276944377f705b3927038dbcd9bfb25a2a2d472879"
QUERIES = "9b460c9bd79a5716db600f63daee2c07f897506f678209f7d11f9755f75eee62"
PAGES = "05cf9b3e297a85a5dd99d0078d2cfa0c785cb3940d9b3eb97dddcf794f691c40"
RECORDS = "bed2a797cf3f459c540e6d48df81a631f27da3b7f341ced1c6a6a737c1df63f4"
DIGEST = "d07c4fc5fbb1bcf33e226654a0911ef5a70aeec2e2c7aac81ac48515c913d824"
RECEIPTS = "5fb52adde688ae7115aafad4df7ba968e1fca2b446c7c90fdf58e7f3ca07b54e"


def windows(companies, data, files):
    keys = {r[0] for p, r in files.items() if Path(p).stem in SCANS}
    keys |= {"601700", "601369", "002596", "601199", "002611", "002705"}
    require(len(keys) == 16, "Changed listing exceptions")
    searches = []
    for c in sorted(keys):
        orgs = {str(r[5]) for r in data["issuers"][c]}
        require(len(orgs) == 1, "Multiple listing identities")
        org = orgs.pop()
        day = date.fromisoformat(companies[c]["day"])
        if c not in WITHDRAWN:
            searches.append((c, org, (day - timedelta(days=12)).isoformat(), day.isoformat()))
        if c in WITHDRAWN or c == "601700":
            searches.append((c, org, (day + timedelta(days=1)).isoformat(), (day + timedelta(days=7)).isoformat()))
    return searches


def read(base):
    companies, original, _, follow, _, files, _ = selection(base)
    searches = windows(companies, original, files)
    require(pin(searches) == QUERIES, "Different issuer windows")
    root = base / ISSUES / "listings" / "additional"
    groups, papers, proofs = catalog(root), {}, {}
    later = {}
    for c, org, first, last in searches:
        rows, pages = inspect(groups, c, first.replace("-", ""), last.replace("-", ""), "")
        proofs.update(pages)
        papers[c, first] = rows
        require(all(str(r[5]) == org for r in rows), "Different issuer on offer")
        if first.replace("-", "") > companies[c]["day"]:
            later[c] = len(rows)
    for c in sorted(WITHDRAWN):
        papers[c, companies[c]["day"]] = follow[c]
    require(pin(proofs) == PAGES and pin(sorted(papers.items())) == RECORDS
            and len(groups) == len(searches), "Changed offering or supplementary records")
    return companies, papers, later, files


def pick(papers):
    documents = {}
    for (code, _), rows in papers.items():
        for r in rows:
            title = norm(r[2])
            if re.search("\u7f51\u4e0b.*(?:\u914d\u552e\u7ed3\u679c|\u53d1\u884c\u7ed3\u679c)|(?:\u7f51\u4e0a\u8d44\u91d1\u7533\u8d2d|\u80a1\u7968|A\u80a1)\u53d1\u884c\u516c\u544a|\u4e0a\u5e02\u9996\u65e5\u98ce\u9669\u63d0\u793a|"
                         "\u6295\u8d44\u98ce\u9669\u7279\u522b\u516c\u544a|\u7f51\u4e0a\u5b9a\u4ef7\u53d1\u884c\u7533\u8d2d\u60c5\u51b5\u53ca\u4e2d\u7b7e|\u7f51\u4e0a\u5b9a\u4ef7\u53d1\u884c\u6447\u53f7\u4e2d\u7b7e", title):
                require(r[0] == code and r[1] not in documents and 0 < r[4] <= 4096, "Unverified offer record")
                documents[r[1]] = r
    return dict(sorted(documents.items()))


def report(base, *, fetch=False):
    _, papers, later, _ = read(base)
    root = base / ISSUES / "listings"
    chosen = pick(papers)
    require(pin(chosen) == DIGEST, "Unreviewed companion publication")
    result = collect(list(chosen), root / "additional", reuse(base) + [root], "offers", fetch=fetch)
    require(result == RECEIPTS, "Different offer papers")
    return dict(total=sum(map(len, papers.values())), documents=len(chosen), later=later, receipts=result,
                issuers=len({r[0] for r in chosen.values()}), labels=Counter(r[0] for r in chosen.values()),
                holdout_locked=True, strategy_input_approved=False, outcomes_examined=False)


def images(base, *, capture=False, progress=False, alternate=False):
    require(inventory(base)["documents"] == 396 and report(base)["documents"] == 58, "Changed offering population")
    _, groups, _, selected = read(base)
    root = base / ISSUES / "listings"
    sources = reuse(base) + [root, root / "additional"]
    schedule = SECOND if alternate else SCANS
    evidence = {**selected, **pick(groups)}
    files = {p: resolve(p, sources)[0] for p in evidence if Path(p).stem in schedule}
    require(all(evidence[p][0] in {r[0] for k, r in selected.items() if Path(k).stem in SCANS} | {"601700"}
                for p in files), "Unexpected issuer in scan set")
    sets = {k: list(range(1, n + 1)) for k, n in schedule.items()}
    expected = SECOND_PROOF if alternate else OCR_PROOF
    language = "chi_sim" if alternate else "chi_sim+eng"
    return register(root / ("ocr-extra" if alternate else "ocr"), files, schedule, sets, expected,
                    dpi=230 if alternate else 240, language=language, mode=6, capture=capture, progress=progress)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--fetch", action="store_true")
    args = cli.parse_args()
    print(json.dumps(report(args.base, fetch=args.fetch), sort_keys=True))
