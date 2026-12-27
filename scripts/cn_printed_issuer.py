"""Read the legal name twice on the same primary report before consulting any financial field."""
from __future__ import annotations

import re

from scripts.cn_contemporary_covers import identify
from scripts.cn_prior_fields import company
from scripts.report_cn_interim_comparisons import norm
from scripts.report_cn_layout_review import DIRECT, NON_NAME
from scripts.report_cn_correction_evidence import pin
from scripts.report_cn_statement_evidence import require


LEGAL = re.compile(r"([\u4e00-\u9fff][\u4e00-\u9fffA-Za-z0-9()\u00b7&-]{1,38}?\u80a1\u4efd(?:\u6709\u9650)?\u516c\u53f8)")
INTRO = re.compile(r"(?:(?:\u516c\u53f8(?:\u7684)?(?:\u6cd5\u5b9a)?(?:\u4e2d\u6587)?(?:\u5168\u79f0|\u540d\u79f0)|\u6cd5\u5b9a\u4e2d\u6587\u540d\u79f0|\u4e2d\u6587\u540d\u79f0|\u4e2d\u6587\u5168\u79f0|\u4f01\u4e1a\u540d\u79f0)[:\uff1a]?)")
PREPARER = re.compile(r"(?:\u7f16\u5236\u5355\u4f4d|\u62a5\u544a\u5355\u4f4d):?")
# A name on the cover may be followed immediately by the exact report caption.
COVER_END = re.compile(r"(?:20[012]\d\u5e74?(?:\u5e74\u5ea6|\u5ea6|\u534a\u5e74\u5ea6?|\u4e2d\u671f|\u7b2c?[\u4e00\u4e0913]\u5b63\u5ea6?)\u62a5\u544a(?:\u5168\u6587)?)?")


def acceptable(hit):
    if hit is None:
        return False
    text = hit[1]
    return not NON_NAME.search(text) and not re.search(r"(?:\u516c\u53f8|\u80a1\u4efd|\u5355\u4f4d|\u540d\u79f0|\u7b80\u79f0|\u4ee3\u7801|\u62a5\u544a|\u5e74\u5ea6|\u5b63\u5ea6|\u80a1\u4e1c|\u524d\u8eab)",
                                                       text.rsplit("\u80a1\u4efd", 1)[0])


def labels(pages):
    found = set()
    cover = [norm(line) for line in pages[0].splitlines() if norm(line)]
    for line in cover[:50]:
        match = LEGAL.match(line)
        if acceptable(match) and COVER_END.fullmatch(line[match.end():]):
            found.add(("cover", 1, pin(match[1]), match[1].endswith("\u80a1\u4efd\u516c\u53f8")))
    for n, body in enumerate(pages, 1):
        flat = norm(body)
        for kind, pattern in (("intro", INTRO), ("preparer", PREPARER)):
            if kind == "intro" and n > 15:
                continue
            for match in pattern.finditer(flat):
                # A historical designation or a subsidiary cannot supply the issuer.
                if re.search(r"(?:\u539f|\u524d|\u5b50|\u80a1\u4e1c|\u66fe\u7528|\u6bcd|\u66f4\u540d\u524d|\u88ab\u6536\u8d2d|\u88ab\u5408\u5e76|\u672c\u6b21\u4ea4\u6613\u524d)$", flat[max(0, match.start()-7):match.start()]):
                    continue
                name = LEGAL.match(flat, match.end())
                if acceptable(name):
                    found.add((kind, n, pin(name[1]), name[1].endswith("\u80a1\u4efd\u516c\u53f8")))
    return found


def evidence(row, item):
    original = [row[k]["identity"] for k in ("pdfium", "pypdf")]
    require(company(*original) == ("uncertain_name", None) and all(v["corrected"] == "exact" for v in original),
            "Previously identified, different period or disputed code")
    if not row["complete"]:
        return dict(status="incomplete", source=None)
    if any(v["printed"] not in DIRECT for v in original):
        return dict(status="no_code", source=None)
    readings = [item["pages"][k] for k in ("pdfium", "pypdf")]
    require([identify(pages, row["code"], row["period"]) for pages in readings] == original,
            "Different code, name or report period")
    a, b = [labels(pp) for pp in readings]
    common = a & b
    names = {t[2] for t in a | b} | {v["legal"] for v in original if v["legal"]}
    roles = {t[0] for t in common}
    shared = [list(t) for t in sorted(common)]
    out = dict(source=pin(item), checks=[pin(sorted(a)), pin(sorted(b))], positions=shared, names=len(names),
               categories=sorted(roles), pages=len({t[1] for t in common}))
    if len(names) > 1:
        status = "competing"
    elif not common:
        status = "no_shared_name"
    elif len(roles) < 2 or out["pages"] < 2:
        status = "single_context"
    elif not any(v[0] in ("intro", "preparer") and w[0] != v[0] and w[1] != v[1] for v in common for w in common):
        status = "same_page"
    else:
        status = "corroborated"
        out.update(legal=shared[0][2], short=shared[0][3])
    return dict(out, status=status)
