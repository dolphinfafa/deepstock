"""Verify earlier full, annual summary and quarterly body reports on their respective capture hosts."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import re

from deepstock.data.store import digest
from scripts.capture_cn_advanced_documents import observation
from scripts.cn_primary_intervals import DEFAULT, FOLDER, SAFETY, SCOPE, load, persist, pin, require, resolve, stores
from scripts.cn_prior_text import extract
from scripts.report_cn_interim_comparisons import norm
from scripts.report_cn_layout_review import DATING, FORMS, YEARS
from scripts.report_cn_prior_covers import inspect
from scripts.report_cn_prior_links import validate

CHECKS = {
    "quantitative": "604aed09b55d6ad4d359255b956a2f5147a446abf35ce10e4419a16c9c17ba69",
    "server": "e6804df8180b6af720e87b2ce6ce598346f2a154ef466f0301e11e6113db1fe6",
}
MISSING = "47b9b2eb93feb2d932d3bdfff5fe97b08099198f8818e5cdf906b772b7aacc6a"
HELD = "009085b2163f54a7ec6d57b4d1959ad031f7156f02be7b4f66c8d6ae61f7d4a1"
# Dated CNINFO public paths absent on the development host, in original order.
CANDIDATES = (
    "20100811/58287388", "20101020/58543742", "20110219/59019311",
    "20110415/59269886", "20110730/59747572", "20121022/61678757",
    "20121022/61678763", "20130424/62411583", "20130828/63007188",
    "20130830/63020333", "20130830/63020334", "20131021/63169594",
    "20131021/63169596", "20131024/63184477", "20131024/63184481",
    "20140422/63882196", "20140428/63928122", "20140430/63948510",
    "20140430/63952662", "20140816/1200132785", "20141021/1200313551",
    "20141028/1200339021", "20141028/1200339022", "20150429/1200931993",
    "20150429/1200931995", "20150801/1201374435", "20150801/1201374436",
    "20160226/1202000262", "20160226/1202000289", "20160422/1202219759",
    "20160422/1202219760", "20160425/1202225483", "20160430/1202279753",
    "20160818/1202577404", "20161026/1202784851", "20161029/1202801685",
    "20161029/1202801687", "20170424/1203360064", "20170426/1203384675",
    "20170428/1203410682", "20170429/1203424287", "20170429/1203424291",
    "20170830/1203893679", "20171017/1204046614", "20171030/1204084400",
    "20171031/1204095879", "20171031/1204096491", "20180426/1204792703",
    "20180428/1204822188", "20180428/1204824742", "20181023/1205522165",
    "20190430/1206160688", "20190831/1206866882", "20191031/1207046849",
    "20200428/1207636079",
)
EXISTING = {
    "61678763": ["002288", "9900007947", 407, "20120930", "full"],
    "63020333": ["000928", "gssz0000928", 156, "20130630", "summary"],
    "63020334": ["000928", "gssz0000928", 702, "20130630", "full"],
    "63169596": ["000928", "gssz0000928", 275, "20130930", "full"],
    "63184481": ["000059", "gssz0000059", 268, "20130930", "full"],
    "1200339022": ["000687", "gssz0000687", 556, "20140930", "full"],
    "1200931995": ["000687", "gssz0000687", 361, "20150331", "full"],
    "1202000262": ["000972", "gssz0000972", 315, "20151231", "summary"],
    "1202801687": ["000972", "gssz0000972", 388, "20160930", "full"],
    "1203410682": ["002247", "9900004830", 281, "20161231", "summary"],
    "1203424287": ["000066", "gssz0000066", 1068, "20161231", "full"],
    "1203893679": ["002247", "9900004830", 213, "20170630", "summary"],
}


def earlier(base):
    paths = [f"finalpage/{v[:4]}-{v[4:6]}-{v[6:]}.PDF" for v in CANDIDATES]
    require(len(paths) == 55 and pin(paths) == MISSING, "Changed earlier paths")
    # A later acquisition may never count as a pre-existing receipt.
    roots = [d for d in stores(base) if d.name != "cn-interval-additions-20261228"]
    receipts = {p: observation(*r) for p in paths if (r := resolve(p, roots))}
    require(len(receipts) == len(EXISTING) == 12 and pin(receipts) == HELD, "Different prior archive")
    records = {}
    for p in receipts:
        code, org, kb, period, role = EXISTING[Path(p).stem]
        records[p] = dict(path=p, code=code, organization=org, kb=kb, period=period,
                          day=p[10:20].replace("-", ""), role=role)
    return records, {p: r[0] for p, r in receipts.items()}


def form(pages, period):
    text = norm("".join(pages[:2]))[:1350].translate(YEARS).translate(DATING)
    suffixes = re.findall(r"(?<![0-9])" + period[:4] + r"\u5e74?" + FORMS[period[4:]] + r"\u62a5\u544a(\u6458\u8981|\u6b63\u6587|\u5168\u6587)?", text)
    labels = {{"\u6458\u8981": "summary", "\u6b63\u6587": "body", "\u5168\u6587": "full"}[v] for v in suffixes if v}
    if not suffixes or len(labels) > 1:
        return "ambiguous"
    return next(iter(labels)) if labels else "full"


def reading(data, item):
    doc = inspect(data, item["code"], item["period"])
    versions = [form(data["pages"][k], item["period"]) for k in ("pdfium", "pypdf")]
    kind = versions[0] if versions[0] == versions[1] else "ambiguous"
    if kind in ("full", "summary") and kind != doc["form"]:
        kind = "ambiguous"
    record = dict(doc, form=kind, versions=versions)
    return dict(record, valid=validate(record, item))


def proof(base, host):
    if host == "server":
        scope = load(base / FOLDER / "intervals", SCOPE)
        held = scope["local"]
        records = {p: scope["files"][p] for p in held}
        require(len(held) == 84, "Different server population")
    else:
        require(host == "quantitative", "Wrong archive")
        records, held = earlier(base)
    ledger, rows = {}, {}
    roots = stores(base)
    for p, version in sorted(held.items()):
        path, sha = resolve(p, roots)
        require(sha == version, "First version changed")
        ledger[p] = observation(path, sha)
        rows[p] = reading(extract(path, limit=10), records[p])
        require(digest(path) == version, "Changed file during inspection")
    return dict(host=host, source=SCOPE, ledger=ledger, records=records, covers=rows, **SAFETY)


def report(host, base=DEFAULT, *, save=False):
    packet = proof(base, host)
    require(pin(packet) == CHECKS[host], "Different introductory readings")
    if save:
        persist(base / FOLDER / "interval-covers", packet)
    return dict(proof=pin(packet), host=host, forms=Counter(r["form"] for r in packet["covers"].values()),
                status=Counter(r["status"] for r in packet["covers"].values()),
                direct=sum(r["valid"] for r in packet["covers"].values()), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("host", choices=["server", "quantitative"])
    cli.add_argument("--base", type=Path, default=DEFAULT)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
