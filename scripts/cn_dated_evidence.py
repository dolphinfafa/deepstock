"""Attach earlier public documents to exact historical terms. No price or later version is selected."""
from __future__ import annotations

from collections import Counter
import re

from deepstock.research.portfolio.adapters.cn import exchange_symbol
from scripts.cn_native_components import AREA as NATIVE, GOOD, ORIGINAL, retained, reviewed, selection
from scripts.cn_release_stream import DIGEST, amount, day, require, roles
from scripts.report_cn_correction_evidence import pin
from scripts.report_cn_filing_checks import RELISTINGS, filing_index
from scripts.report_cn_historical_disclosures import (
    ADDITIONS, FORMER, PAGES, documents, originals, prior_observation,
)
from scripts.report_cn_native_components import REGISTER
from scripts.report_cn_native_exceptions import PROOF
from scripts.report_cn_native_layout import LAYOUT
from scripts.report_cn_native_review import read

FORMER_PROOF = "602a731f2a833c6b686eefefb6003c6fe9323035d7e234469db5025058d9175d"
PDF = re.compile(r"finalpage/(\d{4})-(\d{2})-(\d{2})/[0-9]+\.[Pp][Dd][Ff]")


def document(path, stamp, digest, pages, *, minimum=2):
    match = PDF.fullmatch(path)
    require(match and "".join(match.groups()) == day(stamp) and DIGEST.fullmatch(digest)
            and minimum in (1, 2) and len(set(pages)) >= minimum
            and all(type(n) is int and n > 0 for n in pages), "Unverified publication evidence or citations")
    return dict(path=path, issued=stamp, digest=digest, pages=sorted(set(pages)))


def fact(code, cutoff, period, stamp, token, source, papers, anchors=()):
    require(day(period) < day(stamp) < day(cutoff) <= "20201130" and DIGEST.fullmatch(token)
            and papers and papers[0]["issued"] == stamp and all(stamp <= p["issued"] < cutoff for p in papers)
            and all(a["issued"] < stamp for a in anchors), "Only dated evidence allowed at the observation")
    return dict(code=exchange_symbol(code, stamp), period=period, published=stamp, token=token,
                source=source, citations=papers, anchors=list(anchors))


def corroboration(path, issuer, stamp, role, detail, old, prior, index):
    item = detail[role]
    require(item["link"] in ("direct", "earlier") and item["shared"], "Weak identity or missing citation")
    if item["link"] == "direct":
        return []
    if item["use"] == "unchanged":
        source = old["sources"][role]
        peer = source["peer"]
        identity = index["identities"][peer]
        require(source["link"] == "earlier" and source["path"] == path and identity["code"] == issuer
                and identity["organization"] == index["identities"][path]["organization"]
                and identity["day"] < stamp, "Changed prior name evidence")
        choices = [(peer, identity["day"], index["documents"][peer]["digest"], "earlier_filing")]
    else:
        attached = prior["subjects"][path]
        require(item["use"] in ("summary", "full", "both") and item["use"] == attached["source"],
                "Unknown earlier documents")
        choices = []
        for name in attached["prior"]:
            earlier = prior["reports"][name]
            require(earlier["anchor"] and earlier["code"] == issuer and earlier["day"] < stamp
                    and earlier["organization"] == index["identities"][path]["organization"],
                    "Issuer evidence does not precede this report")
            choices.append((name, earlier["day"], earlier["digest"], earlier["role"]))
    require(choices and len(choices) == len({p[0] for p in choices}), "Missing or repeated anchor")
    for name, d, digest, _ in choices:
        anchor_check(name, d, digest)
    return [dict(path=name, issued=d, digest=digest, kind=kind) for name, d, digest, kind in choices]


def anchor_check(path, issued, digest):
    match = PDF.fullmatch(path)
    require(match and "".join(match.groups()) == day(issued) and DIGEST.fullmatch(digest),
            "Unverified identity reference")


def repeated_pages(path, spec, layout, manual):
    record = layout["records"][path]
    require(spec["digest"] == record["source"], "Different underlying disclosure")
    allowed = set(spec["prior"]) & set(spec["named"])
    for mode in ("old", "fresh"):
        pages = record[mode]
        if record["clean"] and len(pages) >= 2:
            require(set(pages) <= allowed, "New page outside the cited original")
            return pages, mode
    check = manual["items"][path]
    require(check["source"] == spec["digest"] and check["digest"] == spec["token"], "Manual checks disagree")
    pages = sorted(int(k) for k in check["checks"])
    require(len(pages) == 2 and set(pages) <= allowed, "Unknown manually checked cell")
    return pages, "manual_" + check["reason"]


def primary(base):
    native = read(base, NATIVE, REGISTER)
    layout = read(base, "native-layout", LAYOUT)
    manual = read(base, "native-exceptions", PROOF)
    prior, index = retained(base, ORIGINAL), reviewed(base)
    specs, rows, original, labels = selection(base)
    result, support, focused = {}, Counter(), set()
    for row, earlier, level, first, second in zip(rows, original, labels, native["cases"], layout["cases"], strict=True):
        code, cut = key = (row["c"], row["cut"])
        require(key not in result and key == (first["code"], first["cutoff"]) == (second["code"], second["cutoff"])
                and level["primary"] == first["original"] == second["primary"], "Different dated document review")
        group = "annual_only" if level["annual"] in GOOD else "other_evidence"
        facts = {}
        if level["primary"] in GOOD:
            group = "two_readers" if second["supplement"] else "manual"
            if group == "manual":
                focused.add(key)
            for role, part in row["parts"].items():
                path = first["paths"][role]
                spec = specs[path]
                period, stamp, token = part["period"], part["stamp"], part["token"]
                require((period, stamp, token) == (spec["period"], spec["day"], spec["token"])
                        and exchange_symbol(code, stamp)[:6] == spec["code"]
                        and part["releases"] == [[stamp, "unmarked", part["evidence"], path]],
                        "Wrong document or component")
                anchors = corroboration(path, spec["code"], stamp, role, level["detail"], earlier, prior, index)
                pages, mode = repeated_pages(path, spec, layout, manual)
                paper = document(path, stamp, spec["digest"], pages)
                facts[role] = fact(code, cut, period, stamp, token, mode, [paper], anchors)
            require(any(x["source"].startswith("manual_") for x in facts.values()) == (group == "manual"),
                    "Different physical checks")
        result[key] = dict(group=group, facts=facts, signed=row["signed"], strong=level["columns"])
        support[group] += 1
    require(support == {"two_readers": 2930, "manual": 31, "annual_only": 54, "other_evidence": 357}
            and focused == {tuple(k) for k in manual["affected"]}, "Incomplete manual comparison")
    return result


def former(base, keys):
    pages = documents(base / FORMER.name, base / ADDITIONS.name)
    versions, proof = originals(base / FORMER.name, pages)
    require(proof == FORMER_PROOF, "Changed former-listing references")
    lookup = {(r["symbol"], r["period"], r["publication"]): r for r in filing_index()
              if r["category"] == "prior_listing"}
    results = {}
    for code, cut in sorted(keys):
        require(code in RELISTINGS and cut < RELISTINGS[code][1], "This is a different exchange lifetime")
        earlier = versions[code]
        visible = {p: (d, v) for p, history in earlier.items() for d, v in history.items() if d < cut}
        require(visible and len(visible) == sum(d < cut for x in earlier.values() for d in x),
                "Missing or conflicting former terms")
        check = ("20100930", "20111025", pages["prior"][1]) if code == "601268.SH" else None
        category, expected = prior_observation(earlier, cut, check)
        facts, amounts, witness = {}, {}, []
        for role, p in roles(max(visible)).items():
            source = "former_original"
            if p in visible:
                stamp, values = visible[p]
                value, = values
                item = lookup[code, p, stamp]
                require(item["amount_sha256"] == amount(value), "Different former statement amount")
                name = item["source"].removeprefix("https://static.cninfo.com.cn/")
                paper = document(name, stamp, item["document_sha256"], [int(item["page"])], minimum=1)
            else:
                require(check and p == check[0] and role == "interim" and check[1] < cut, "Missing former report")
                _, stamp, value = check
                dt, file, digest = PAGES["prior"]
                paper = document("finalpage/" + dt + "/" + file + ".PDF", stamp, digest, [13, 14])
                source = "former_comparative"
            token = amount(value)
            facts[role] = fact(code, cut, p, stamp, token, source, [paper])
            amounts[role] = value
            witness.append([{"annual": "prior_annual", "interim": "prior_period"}.get(role, role), p, stamp, token])
        total = amount(amounts["current"] + amounts.get("annual", 0) - amounts.get("interim", 0))
        mixed = any(f["source"] == "former_comparative" for f in facts.values())
        require(pin([witness, total]) == expected and mixed == (category == "contemporaneous_comparison"),
                "Changed signed history for a former listing")
        results[code, cut] = dict(group="former_comparative" if mixed else "former_original", facts=facts, signed=total)
    require(Counter(v["group"] for v in results.values()) == {"former_original": 67, "former_comparative": 4},
            "Different former report group")
    return results
