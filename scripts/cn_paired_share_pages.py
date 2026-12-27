"""Find original share-table and dated action locations with no market fields or printed amounts."""
from __future__ import annotations

import argparse
from collections import Counter
from itertools import zip_longest
import json
from pathlib import Path
import re

from scripts.cn_paired_share_readings import (
    DEFAULT, ENGINES, INDEX, PUBLICATIONS, ROOT, SAFETY, WORDS, assignments, index, load, local, norm, persist, pin,
    require, stores,
)


CHECKS = {
    "before": r"(?:\u672c\u6b21|\u672c\u62a5\u544a\u671f|\u62a5\u544a\u671f)?(?:\u53d8\u52a8|\u53d8\u5316|\u53d8\u66f4|\u8f6c\u80a1|\u589e\u53d1|\u53d1\u884c|\u5206\u7ea2|\u5206\u6d3e|\u56de\u8d2d|\u4e0a\u5e02|\u6d41\u901a|\u6ce8\u9500|\u89e3\u9501|\u89e3\u9664\u9650\u552e|\u8c03\u6574)\u524d",
    "after": r"(?:\u672c\u6b21|\u672c\u62a5\u544a\u671f|\u62a5\u544a\u671f)?(?:\u53d8\u52a8|\u53d8\u5316|\u53d8\u66f4|\u8f6c\u80a1|\u589e\u53d1|\u53d1\u884c|\u5206\u7ea2|\u5206\u6d3e|\u56de\u8d2d|\u4e0a\u5e02|\u6d41\u901a|\u6ce8\u9500|\u89e3\u9501|\u89e3\u9664\u9650\u552e|\u8c03\u6574)\u540e",
    "initial": r"\u671f\u521d|\u5e74\u521d|\u4e0a\u5e74\u672b|\u4e0a\u5e74\u5e74\u5e95",
    "end": r"\u671f\u672b|\u5e74\u672b|\u5e74\u5e95",
    "delta": r"\u53d8\u52a8\u589e\u51cf|\u672c\u671f\u589e\u51cf|\u672c\u671f\u53d8\u52a8|\u672c\u6b21\u53d8\u52a8|\u672c\u671f\u589e\u52a0|\u672c\u671f\u51cf\u5c11",
    "count": r"\u6570\u91cf|\u80a1\u6570|\u80a1\u672c\u6570",
    "percent": r"\u6bd4\u4f8b|\u5360\u6bd4",
    "unit": r"\u5355\u4f4d[:\u4e3a]?(?:\u4eba\u6c11\u5e01)?\u80a1(?:\u4efd)?|\u6570\u91cf\(\u80a1\)|\u80a1\u6570\(\u80a1\)|\u80a1\u4efd\u6570\(\u80a1\)",
    "scaled": r"\u5355\u4f4d[:\u4e3a]?(?:\u4eba\u6c11\u5e01)?(?:\u4e07|\u5343|\u767e\u4e07|\u4ebf)\u80a1|(?:\u6570\u91cf|\u80a1\u6570)\((?:\u4e07|\u5343|\u767e\u4e07|\u4ebf)\u80a1\)",
    "unchanged": r"\u80a1\u4efd\u603b\u6570.{0,9}\u80a1\u672c\u7ed3\u6784.{0,9}(?:\u672a\u53d1\u751f|\u6ca1\u6709|\u65e0\u53d8\u5316)|\u80a1\u672c\u7ed3\u6784.{0,9}\u672a\u53d1\u751f\u53d8[\u52a8\u5316]|\u80a1\u4efd.{0,8}\u672a\u53d1\u751f\u53d8[\u52a8\u5316]",
    "holders": r"\u524d(?:\u5341|10)\u540d.{0,12}\u80a1\u4e1c|\u524d(?:\u5341|10)\u4f4d.{0,12}\u80a1\u4e1c",
    "distribution": r"\u6743\u76ca\u5206\u6d3e|\u6743\u76ca\u5206\u914d|\u6d3e\u53d1\u73b0\u91d1|\u80a1\u6743\u767b\u8bb0\u65e5|\u5229\u6da6\u5206\u914d\u5b9e\u65bd",
    "reference": r"\u4e3a\u57fa\u6570|\u6263\u9664.{0,20}\u80a1\u672c|\u57fa\u6570\u4e3a|\u80a1\u672c\u57fa\u6570|\u53c2\u4e0e.{0,6}\u5229\u6da6\u5206\u914d",
    "implementation": r"\u5b9e\u65bd\u524d|\u5df2\u5b8c\u6210|\u5b8c\u6210\u767b\u8bb0|\u5df2\u529e\u7406|\u751f\u6548\u65e5|\u5b9e\u65bd\u540e|\u4e0a\u5e02\u6d41\u901a\u65e5|\u4e0a\u5e02\u6d41\u901a\u65f6\u95f4|\u6ce8\u9500\u5b8c\u6bd5|\u5df2\u5b9e\u65bd|\u5b9e\u65bd\u5b8c\u6bd5|\u5b8c\u6210\u6ce8\u9500",
    "possible": r"\u62df\u5b9e\u65bd|\u5c1a\u9700|\u5c1a\u672a\u5b8c\u6210|\u9700\u7ecf.{0,18}\u6279\u51c6|\u8349\u6848|\u6682\u7f13|\u5ef6\u671f|\u7ec8\u6b62|\u64a4\u56de|\u53d6\u6d88|\u9884\u6848",
    "as_of": r"\u622a\u81f3|\u622a\u6b62|\u767b\u8bb0\u65e5|\u9664\u6743\u65e5|\u751f\u6548\u65e5\u671f",
    "value_unity": r"(?:\u6bcf\u80a1\u7968\u9762\u91d1\u989d|\u6bcf\u80a1\u9762\u503c|\u6bcf\u80a1\u7968\u9762\u4ef7\u503c|\u6bcf\u80a1\u91d1\u989d|\u6bcf\u80a1\u9762\u989d)(?:\u4e3a)?(?:\u4eba\u6c11\u5e01)?(?:1(?:\.0{1,2})?|\u4e00|\u58f9)\u5143",
}
LOCATION = {"initial": "1b152afdd4c1fd0d70e88211bcb63eac31631cdb013f86d217f20627430fd2c3", "server": "f49040ff04727dc06762852e6bd8f1634e192d71586da0de1435668e17ca26a3", "quantitative": "aaf3d4ee644ab8ac2b0a20fa242f510748d584d30e96c5bcedcd9b3b5defaaad"}


def tags(text):
    matches = {k for k, pat in (WORDS | CHECKS).items() if re.search(pat, text)}
    if len(re.findall(CHECKS["count"], text)) >= 2:
        matches.add("twice")
    return matches


def regions(data):
    native = data["pages"]
    pages = {}
    for i, pair in enumerate(zip_longest(*(native[lib] for lib in ENGINES), fillvalue=""), 1):
        words = [tags(norm(p)) for p in pair]
        both = words[0] & words[1]
        other = words[0] ^ words[1]
        if both or other:
            pages[str(i)] = dict(both=sorted(both), extra=sorted(other))
    return pages


def inspect_pages(pages):
    marks = {int(i): set(v["both"]) for i, v in pages.items()}
    result = {k: [] for k in ("movement", "begin_end", "class_table", "unchanged", "distribution", "implementation",
                               "unit_value", "same_page")}
    for n, words in sorted(marks.items()):
        if {"unrestricted", "total"} <= words:
            result["same_page"].append(n)
        if "unchanged" in words:
            result["unchanged"].append(n)
        if "value_unity" in words:
            result["unit_value"].append(n)
        if {"distribution", "reference"} <= words and words & {"as_of", "total", "dated"}:
            result["distribution"].append(n)
        if "implementation" in words and words & {"unrestricted", "restricted", "total"}:
            result["implementation"].append(n)
        if {"unrestricted", "restricted"} <= words and words & {"total", "structure"}:
            result["class_table"].append(n)
        for name, headers in (("movement", {"before", "after"}), ("begin_end", {"initial", "end"})):
            if not headers <= words or not words & {"count", "percent", "structure", "delta"}:
                continue
            for end in range(n, n + 3):
                window = set().union(*(marks.get(t, set()) for t in range(n, end+1)))
                if {"total", "unrestricted"} <= window and window & {"restricted", "local"}:
                    result[name].append([n, end])
                    break
    return result


def verify(base, host):
    table = load(base / ROOT / "indices", INDEX[host])
    paths = assignments(base, host)
    docs = load(base / ROOT / "titles", PUBLICATIONS)["documents"]
    require(table["host"] == host and table["records"].keys() == paths.keys() and table["ledger"] == pin(paths)
            and table["selection"] == PUBLICATIONS, "Document list does not match native page index")
    roots, entries = stores(base), {}
    for p, source in sorted(paths.items()):
        doc, proof = local(base, p, source, roots)
        item = table["records"][p]
        require(dict(source=source[0], text=proof, **index(doc)) == item, "Changed original page reading")
        pages = regions(doc)
        found = inspect_pages(pages) if item["clean"] else {}
        # Record locations even when the document is unsuitable for a complete review.
        entries[p] = dict(file=source[0], text=proof, clean=item["clean"], pages=pin(pages),
                          events=found, title=pin(docs[p]))
    return dict(host=host, index=INDEX[host], records=entries, **SAFETY)


def count(packet, documents):
    groups = {}
    for p, item in packet["records"].items():
        meta = documents[p]
        kind = "standard_full" if meta["standard"] and meta["form"] == "full" else "other"
        bag = groups.setdefault(kind, Counter())
        bag.update(files=1, clean=int(item["clean"]))
        bag.update(k for k, v in item["events"].items() if v)
    return groups


def population(packet, documents):
    sets = {key: set() for key in ("all", "movement", "begin_end", "full", "full_movement", "full_stable")}
    for p, item in packet["records"].items():
        issuer = documents[p]["code"]
        sets["all"].add(issuer)
        full = documents[p]["standard"] and documents[p]["form"] == "full"
        if full:
            sets["full"].add(issuer)
        for key in ("movement", "begin_end"):
            if item["events"].get(key):
                sets[key].add(issuer)
        if full and item["events"].get("movement"):
            sets["full_movement"].add(issuer)
        if full and item["events"].get("unchanged"):
            sets["full_stable"].add(issuer)
    sets["either_layout"] = sets["movement"] | sets["begin_end"]
    sets["full_either"] = sets["full_movement"] | sets["full_stable"]
    return {k: len(values) for k, values in sets.items()}


def report(host, base=DEFAULT.parent, *, save=False):
    packet = verify(base, host)
    require(pin(packet) == LOCATION[host], "Different printed references")
    if save:
        persist(base / ROOT / "locations", packet)
    documents = load(base / ROOT / "titles", PUBLICATIONS)["documents"]
    return dict(proof=LOCATION[host], summary=count(packet, documents), issuers=population(packet, documents), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("host", choices=sorted(INDEX))
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
