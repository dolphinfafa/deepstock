"""Read the newly located 2010 original for the former listing using two local PDF engines."""
from __future__ import annotations

import argparse
import json
import re
import unicodedata
from pathlib import Path

import httpx

from deepstock.strategies.cn.auction.forward import _command_lock
from scripts.capture_cn_advanced_documents import observation, refusal
from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.capture_cn_prior_documents import Bounded
from scripts.cn_prior_text import extract
from scripts.cn_public_reports import pin, resolve, retrieve
from scripts.report_cn_interim_comparisons import norm
from scripts.report_cn_statement_evidence import require
from scripts.report_cn_correction_evidence import amount

FOLDER = "cn-missing-original-20261227"
PAPER = "finalpage/2010-10-22/58554677.PDF"
LIMIT = 4 * 2**20


RECEIPT = ["09a08c6a6e5dc655494504d261c8880196dd93e2efc49aef15759b7150c81483",
           "2026-12-27T04:51:13.421238+00:00", 194611]
TEXTS = "614bc287ebdb6b29d45db6e249c9473e89286d095b20ed2fbaded6c9c452efe2"


def inspect(base, *, fetch=False):
    root = base / FOLDER
    require(not (root / "refused.json").exists(), "Review earlier refusal")
    if fetch:
        root.mkdir(exist_ok=True, parents=True)
        with _command_lock(root, "acquisition") as acquired:
            require(acquired, "Concurrent request")
            stores = [d.parent for d in base.glob("cn-*/pdf") if d.parent != root]
            require(not resolve(PAPER, stores), "Another retained copy")
            if not resolve(PAPER, [root]):
                hooks = {"response": [lambda response: refusal(root, response)]}
                with httpx.Client(follow_redirects=False, event_hooks=hooks) as client:
                    retrieve(Bounded(client, LIMIT), PAPER, root)
    result = resolve(PAPER, [root])
    require(result, "Missing first page")
    entry = observation(*result)
    require(entry[2] <= LIMIT, "Over-size document")
    item = extract(result[0])
    require(not any(item["issues"].values()) and len({len(r) for r in item["pages"].values()}) == 1,
            "Incomplete third-quarter reading")
    return entry, item


PROOF = "6ad60289ff22976389a87b4bbec2cc79a15939f1e1f94f0df4006bd7f76bbda3"
ISSUER = "\u4e8c\u91cd\u96c6\u56e2(\u5fb7\u9633)\u91cd\u578b\u88c5\u5907\u80a1\u4efd\u6709\u9650\u516c\u53f8"
SUMMARY = "\u62a5\u544a\u671f(7-9\u6708)\u5e74\u521d\u81f3\u62a5\u544a\u671f\u671f\u672b(1-9\u6708)\u672c\u62a5\u544a\u671f\u6bd4\u4e0a\u5e74\u540c\u671f\u589e\u51cf(%)"
COLUMNS = "\u9879\u76ee\u672c\u671f\u91d1\u989d(7-9\u6708)\u4e0a\u671f\u91d1\u989d(7-9\u6708)\u5e74\u521d\u81f3\u62a5\u544a\u671f\u671f\u672b\u91d1\u989d(1-9\u6708)\u4e0a\u5e74\u5e74\u521d\u81f3\u62a5\u544a\u671f\u671f\u672b\u91d1\u989d(1-9\u6708)"
CASH = re.compile(r"(-?)([1-9][0-9]{0,2}(?:,[0-9]{3})*|0)\.([0-9]{2})")


def read_row(text, label, count, *, rate=False):
    flat = unicodedata.normalize("NFKC", text).replace("\u2212", "-").split()
    require(norm(flat[0]) == label and len(flat) == 1 + count + int(rate)
            and (not rate or re.fullmatch(r"-?[0-9]+\.[0-9]{2}", flat[-1])), "Unverified label or width")
    result = []
    for term in flat[1:1 + count]:
        hit = CASH.fullmatch(term)
        require(hit, "Invalid signed amount")
        result.append((-1 if hit[1] else 1) * int(hit[2].replace(",", "") + hit[3]))
    return result


def read_pages(pages, engine):
    require(len(pages) == 18 and norm(pages[0]) == ISSUER + "6012682010\u5e74\u7b2c\u4e09\u5b63\u5ea6\u62a5\u544a",
            "Wrong issuer or fiscal period")
    summary, columns, statement = [[v.strip() for v in pages[n - 1].splitlines() if v.strip()] for n in (3, 13, 14)]
    start, stop, end = (30, 36, 14) if engine == "pdfium" else (26, 27, 7)
    require(norm("".join(summary[start:stop])) == SUMMARY and norm(columns[3]) == "\u5408\u5e76\u5229\u6da6\u8868"
            and norm(columns[4]) == "\u7f16\u5236\u5355\u4f4d:" + ISSUER and norm(columns[5]) == "\u5355\u4f4d:\u5143\u5e01\u79cd:\u4eba\u6c11\u5e01\u5ba1\u8ba1\u7c7b\u578b:\u672a\u7ecf\u5ba1\u8ba1"
            and norm("".join(columns[6:end])) == COLUMNS, "Wrong summary heading or consolidated units")
    key = read_row(summary[stop], "\u5f52\u5c5e\u4e8e\u4e0a\u5e02\u516c\u53f8\u80a1\u4e1c\u7684\u51c0\u5229\u6da6(\u5143)", 2, rate=True)
    consolidated = read_row(statement[5] + statement[6], "\u5f52\u5c5e\u4e8e\u6bcd\u516c\u53f8\u6240\u6709\u8005\u7684\u51c0\u5229\u6da6", 4)
    require(key == consolidated[::2], "Wrong current quarter or year-to-date cell")
    return key, consolidated


def read(base, *, fetch=False):
    entry, item = inspect(base, fetch=fetch)
    require(entry == RECEIPT and pin(item) == TEXTS, "Changed retention or text")
    a, b = [read_pages(item["pages"][engine], engine) for engine in ("pdfium", "pypdf")]
    require(a == b, "Original findings differ")
    summary, statement = a
    record = dict(period="20100930", code="601268.SH", issued="20101022", path=PAPER, receipt=entry,
                  texts=TEXTS, pages=[1, 3, 13, 14], summary=[amount(x) for x in summary],
                  statement=[amount(x) for x in statement], column=3, token=amount(summary[1]),
                  strategy_input_approved=False, outcomes_examined=False, input_changes=0, holdout_locked=True)
    require(pin(record) == PROOF, "Different two-reader evidence")
    return record, summary[1]


def report(base, *, fetch=False):
    data, _ = read(base, fetch=fetch)
    return dict(proof=pin(data), source=data["receipt"][0], evidence=data["pages"],
                strategy_input_approved=False, outcomes_examined=False, input_changes=0, holdout_locked=True)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--fetch", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
