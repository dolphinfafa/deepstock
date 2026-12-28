"""Independent, bounded native text readings of original development listing papers."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import date
import gzip
import json
from pathlib import Path
import re
import shutil

from deepstock.data.store import digest
from scripts.capture_cn_monthly_listing_files import FOLDER, PREFIX, PROOF as RECEIPTS, REVIEW as TITLES
from scripts.cn_prior_text import VERSIONS, encode_reading, extract
from scripts.report_cn_issue_prices import ANNOUNCE, CODES, FIRST_TRADE, IPO, WHEN, norm
from scripts.report_cn_monthly_listing_title_coverage import (
    DEFAULT, GUARDS, ROOT, SECURITY, load, paths, persist, pin, require, resolve,
)


LIMIT = 24
CACHE = "text-24"
SERVER = "c3154e06f5fd5c7eae880b915bf974aae026b40905672c3893a397662e50c842"
PROOF = "56ba82f5c85732e06107c7cef5e6b0d040d476004dbdc545147bc4d0fe58e9a4"


def archive(base, host, *, partial=False):
    require(host in ("server", "quantitative") and (not partial or host == "quantitative"), "Wrong host")
    schedule = load(base / ROOT / "paper-queue", TITLES)
    new = {}
    if host == "quantitative":
        doc = load(base / ROOT / "prior-originals", PREFIX if partial else RECEIPTS)
        new = {r["path"]: r["receipt"] for r in doc["records"]}
        n = 655 if partial else 1043
        require(list(new) == schedule["queue"][:n] and len(new) == len(doc["records"]) == n,
                "Different listing document order")
    folders = paths(base)
    for issuer in schedule["records"]:
        for ref in issuer["papers"]:
            part = ref["path"]
            if not ref["prior"] or ref["cancelled"] or ref["host"] != host and part not in new:
                continue
            require(SECURITY.fullmatch(part) and ref["day"] == part[10:20].replace("-", "")
                    and 0 < (date.fromisoformat(issuer["day"])-date.fromisoformat(ref["day"])).days <= 12,
                    "Invalid earlier listing date")
            if part in new:
                require(ref["collect"] and ref["host"] is None, "Duplicate native reading")
                version = new.pop(part)
                found = resolve(part, [base / ROOT / FOLDER])
            else:
                require(not ref["collect"], "Different original host")
                version = ref["receipt"]
                found = resolve(part, folders)
            require(found and found[1] == version, "Changed disclosure bytes")
            yield issuer, ref, found
    require(not new, "Missing listing document")


def reading(file, version, folder, *, create=False):
    require(digest(file) == version, "Unverified document")
    destination = folder / (version+".json.gz")
    if not destination.is_file():
        require(create, "Native text missing")
        folder.mkdir(exist_ok=True, parents=True)
        require(shutil.disk_usage(folder).free > 10 * 2**30, "Insufficient cache reserve")
        item = dict(extract(file, limit=LIMIT), source=version, limit=LIMIT)
        body, raw = encode_reading(item)
        tmp = destination.with_suffix(".tmp")
        with tmp.open("xb") as stream:
            stream.write(gzip.compress(raw, compresslevel=4, mtime=0))
        tmp.replace(destination)
    packet = json.loads(gzip.decompress(destination.read_bytes()))
    data = packet["data"]
    require(pin(data) == packet["proof"] and data["source"] == version and data["limit"] == LIMIT
            and data["readers"] == VERSIONS and set(data["pages"]) == set(data["issues"]) == {"pdfium", "pypdf"}
            and all(len(v) <= LIMIT for v in data["pages"].values()), "Changed bounded native reading")
    return data, packet["proof"]


def prepare(base, host, *, partial=False, progress=False):
    results = []
    for _, _, (file, version) in archive(base, host, partial=partial):
        item, proof = reading(file, version, base / ROOT / CACHE, create=True)
        results.append([version, proof, [len(item["pages"][lib]) for lib in ("pdfium", "pypdf")],
                        any(item["issues"].values())])
        if progress and (len(results) in (1, 5, 20) or len(results) % 50 == 0):
            print("Read", len(results), flush=True)
    expected = 370 if host == "server" else 676 if partial else 1064
    require(len(results) == expected, "Missing original text")
    return dict(proof=pin(results), total=len(results), issues=sum(r[3] for r in results),
                pages=sum(sum(r[2]) for r in results), unmatched=sum(r[2][0] != r[2][1] for r in results))


# Parse labelled stock short names with an explicit end delimiter.
# Never select among candidates by looking up the provider's name.
TOKEN = r"[A-Za-z0-9\u4e00-\u9fff*\-]{2,9}?"
HEADER = r"(?:A\u80a1(?:\u80a1\u7968|\u8bc1\u5238)?|\u4eba\u6c11\u5e01\u666e\u901a\u80a1|\u80a1\u7968(?:\u4ea4\u6613|\u4e0a\u5e02)?|\u8bc1\u5238(?:\u4ea4\u6613)?|\u4e0a\u5e02\u4ea4\u6613)\u7b80\u79f0"
START = HEADER + r"(?:\u4e3a|\u662f)?[:\u4e3a]?"
QUOTED = re.compile(START + r"""["\u201c\u300c\u300e(](""" + TOKEN + r""")[\u201d"\u300d\u300f)]""")
PLAIN = re.compile(START + r"(" + TOKEN + r")(?=$|[,\u3002;\u3001(\n]|\u80a1\u7968\u4ee3\u7801|\u8bc1\u5238\u4ee3\u7801|\u4ea4\u6613\u4ee3\u7801|\u516c\u544a\u7f16\u53f7|\u80a1\u7968\u7b80\u79f0|\u8bc1\u5238\u7b80\u79f0)")
KINDS = (("ipo", IPO), ("relisting", re.compile("\u91cd\u65b0\u4e0a\u5e02")), ("merger", re.compile("\u5438\u6536\u5408\u5e76")),
         ("separation", re.compile("\u5206\u7acb")))
LIBS = ("pdfium", "pypdf")


def printed_names(raw):
    lines = "\n".join(norm(line) for line in raw.splitlines())
    flat = norm(raw)
    names = {m[1] for m in QUOTED.finditer(flat)}
    for match in PLAIN.finditer(lines):
        name = match[1]
        if re.search(r"\d$", name) and lines[match.end():].startswith("\u3001"):
            continue
        if not name.startswith(("\u4e3a", "\u662f", "\u53d8\u66f4", "\u7531", "\u4ecd\u4e3a", "\u4e0d\u53d8")):
            names.add(name)
    return sorted(names)


def evidence(pages):
    names, codes, dates, invalid = [], [], [], []
    for n, raw in enumerate(pages, 1):
        flat = norm(raw)
        lines = "\n".join(norm(s) for s in raw.splitlines())
        names.extend([n, pin(v)] for v in printed_names(raw))
        codes.extend([n, code] for code in sorted({m[1] for m in CODES.finditer(lines)}))
        for kind, pattern in (("listing", WHEN), ("venue", ANNOUNCE), ("trade", FIRST_TRADE)):
            for m in pattern.finditer(flat):
                try:
                    day = date(*map(int, m.groups())).strftime("%Y%m%d")
                except ValueError:
                    invalid.append([n, kind, pin(m[0])])
                else:
                    dates.append([n, kind, day])
    start = norm("".join(pages[:4]))
    return dict(pages=len(pages), names=names, codes=codes, dates=dates, invalid=invalid,
                kinds=[k for k, pattern in KINDS if pattern.search(start)],
                readable=bool(start), title="\u4e0a\u5e02\u516c\u544a\u4e66" in start, text=pin(pages))


def mark(found, target):
    if not found:
        return "absent"
    return "exact" if found == {target} else "mixed" if target in found else "different"


def compare(file, code, day):
    singles = []
    summaries = []
    for k in LIBS:
        view = file[k]
        names = {r[-1] for r in view["names"]}
        single = next(iter(names)) if len(names) == 1 else None
        singles.append(single)
        summaries.append(dict(code=mark({r[-1] for r in view["codes"]}, code),
                              date=mark({r[-1] for r in view["dates"]}, day),
                              names=len(names), issue=bool(view["invalid"] or view["errors"]),
                              title=view["title"], readable=view["readable"]))
    unique = singles[0] if singles[0] and singles[0] == singles[1] else None
    reasons = []
    for tag in ("code", "date"):
        if any(s[tag] != "exact" for s in summaries):
            reasons.append(tag)
    if not unique:
        reasons.append("name")
    if not all(s["title"] for s in summaries):
        reasons.append("title")
    if file["pdfium"]["pages"] != file["pypdf"]["pages"] or any(
            s["issue"] or not s["readable"] for s in summaries):
        reasons.append("reading")
    return dict(single=unique, readers=summaries, missing=reasons, confirmed=not reasons)


def key_facts(issuer, ref, version, item, proof):
    require(item["source"] == version and pin(item) == proof and ref["prior"] and not ref["cancelled"]
            and ref["day"] < issuer["day"], "Different reading or cutoff")
    info = {k: dict(evidence(item["pages"][k]), errors=item["issues"][k]) for k in LIBS}
    result = compare(info, issuer["code"], issuer["day"])
    return dict(code=issuer["code"], day=issuer["day"], released=ref["day"], path=ref["path"],
                reference=pin(ref), receipt=version, source=proof, evidence=info, result=result)


def inspect(base, host, *, partial=False):
    rows = []
    for issuer, ref, (file, version) in archive(base, host, partial=partial):
        record, proof = reading(file, version, base / ROOT / CACHE)
        rows.append(key_facts(issuer, ref, version, record, proof))
    expected = 370 if host == "server" else 676 if partial else 1064
    require(len(rows) == len({r["path"] for r in rows}) == expected, "Incomplete listing text")
    sources = [TITLES] if host == "server" else [TITLES, PREFIX if partial else RECEIPTS]
    return dict(host=host, records=rows, inputs=sources, readers=VERSIONS, limit=LIMIT, partial=partial, **GUARDS)


def counts(doc):
    rows = doc["records"]
    issues = Counter(t for r in rows for t in r["result"]["missing"])
    return dict(files=len(rows), issuers=len({r["code"] for r in rows}),
                exact=sum(r["result"]["confirmed"] for r in rows), issues=issues,
                both_names=sum(bool(r["result"]["single"]) for r in rows),
                combinations=Counter("+".join(r["result"]["missing"]) or "complete" for r in rows))


def report(base=DEFAULT.parent, *, host, save=False):
    doc = inspect(base, host)
    tag = SERVER if host == "server" else PROOF
    require(pin(doc) == tag, "Different native listing evidence")
    if save:
        require(persist(base / ROOT / "printed-24", doc) == tag, "Changed native result")
    return dict(proof=tag, counts=counts(doc), **GUARDS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--host", required=True, choices=("server", "quantitative"))
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
