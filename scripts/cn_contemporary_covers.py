"""Read two independent text orderings of the opening pages. Retain all evidence warnings."""
from __future__ import annotations

import re
import subprocess

from scripts.cn_public_reports import resolve
from scripts.report_cn_component_catalog import DOCUMENTS, roots
from scripts.report_cn_correction_evidence import pin
from scripts.report_cn_interim_pages import physical
from scripts.report_cn_interim_comparisons import norm
from scripts.report_cn_layout_review import caption, identity, legal_name
from scripts.report_cn_statement_evidence import require

DUPLICATE = re.compile(r"(?<![0-9])((?:20[01][0-9]|2020)\u5e74?\u7b2c[\u4e00\u4e0913]\u5b63\u5ea6)\u5b63\u5ea6(?=\u62a5\u544a)")


def opening(file, order, limit=2):
    require(order in ("-raw", "-layout") and limit in (2, 10), "Invalid cover scope")
    raw = subprocess.run(["pdftotext", order, "-f", "1", "-l", str(limit), str(file), "-"],
                         capture_output=True, check=True, timeout=110).stdout
    pages = physical(raw.decode("utf-8").split("\f"))
    require(0 < len(pages) <= limit, "Invalid introductory pages")
    return pages


def identify(pages, code, period):
    require(pages and len(code) == 6, "Missing issuer pages")
    # Repeated quarter words must be literal and contiguous, with a year, ordinal and report type.
    compact = ["\n".join(norm(line) for line in page.splitlines()) for page in pages[:2]]
    fixed = [DUPLICATE.sub(r"\1", page) for page in compact]
    name = legal_name(fixed[0])
    return dict(original=caption(pages, period), corrected=caption(fixed, period),
                doubled=fixed != compact, legal=pin(name) if name else None, printed=identity(pages, code))


def decision(a, b, prior):
    """A competing code, period or name cannot be erased by a second rendering."""
    if "other_code" in (a["printed"], b["printed"], prior["identifier"]):
        return "other_code"
    if any(v in {"other", "multiple"} for v in [prior["caption"], a["original"], b["original"]]):
        return "competing_caption"
    if a["corrected"] != "exact" or b["corrected"] != "exact":
        return "missing_caption"
    if not a["legal"] or not b["legal"]:
        return "missing_name"
    if a["legal"] != b["legal"] or (prior["company"] and prior["company"] != a["legal"]):
        return "other_name"
    if prior["caption"] != "exact":
        return "doubled" if a["doubled"] and b["doubled"] else "unverified_form"
    return "standard"


def inspect_papers(base, records, identities, papers, progress=False):
    sources = roots(base) + [base / DOCUMENTS]
    results = {}
    for i, path in enumerate(sorted(papers), 1):
        file, sha = resolve(path, sources)
        prior = identities[path]
        code, period = prior["code"], prior["period"]
        require(records[path]["digest"] == sha and papers[path][1] == period, "Changed report or subject")
        a, b = [identify(opening(file, order), code, period) for order in ("-layout", "-raw")]
        require(prior["caption"] == a["original"], "Cover caption changed")
        results[path] = dict(layout=a, raw=b, digest=sha, verdict=decision(a, b, prior))
        if progress and i % 300 == 0:
            print(dict(introductions=i, total=len(papers)), flush=True)
    return results
