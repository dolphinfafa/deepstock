"""Isolate the printed period of one third-quarter title published before its stated quarter."""
from __future__ import annotations

import argparse
import json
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

FOLDER = "cn-comparative-cover-20261227"
PAPER = "finalpage/2016-04-26/1202238340.PDF"
LIMIT = 4 * 2**20


RECEIPT = ["fb4920d53872982e2dd808af8af0c633b9da532604420b4a76558fcefb13331a", "2026-12-27T04:51:28.895970+00:00", 501325]
PAGE = "8ba0e6acd5c09657e5e9d05dd9443319cf3f9a3a21b1678917315cd5b762acc1"
HEADING = "\u5c71\u897f\u5170\u82b1\u79d1\u6280\u521b\u4e1a\u80a1\u4efd\u6709\u9650\u516c\u53f82015\u5e74\u7b2c\u4e09\u5b63\u5ea6\u62a5\u544a1/19\u516c\u53f8\u4ee3\u7801:600123\u516c\u53f8\u7b80\u79f0:\u5170\u82b1\u79d1\u521b\u5c71\u897f\u5170\u82b1\u79d1\u6280\u521b\u4e1a\u80a1\u4efd\u6709\u9650\u516c\u53f82015\u5e74\u7b2c\u4e09\u5b63\u5ea6\u62a5\u544a"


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
    item = extract(result[0], limit=1)
    require(not any(item["issues"].values()) and all(len(r) == 1 for r in item["pages"].values()),
            "Incomplete first page")
    pages = [norm(r[0]) for r in item["pages"].values()]
    return entry, item, pages


def report(base, *, fetch=False):
    entry, item, pages = inspect(base, fetch=fetch)
    require(entry == RECEIPT and pin(item) == PAGE and pages == [HEADING, HEADING],
            "Competing first-page dates or identities")
    return dict(code="600123", period="20150930", publication="20160426", source=entry[0], proof=PAGE,
                input_changes=0, holdout_locked=True, strategy_input_approved=False, outcomes_examined=False)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--fetch", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
