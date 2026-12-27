"""Bounded, offline supplement for five long offering attachments. Retain both initial refusals."""
from __future__ import annotations

import argparse
import gzip
import json
from pathlib import Path
import shutil

from deepstock.data.store import digest
from scripts.capture_cn_comparative_leads import DEFAULT, ledger, site
from scripts.cn_comparative_gaps import LOCKS, pin, require
from scripts.cn_prior_text import VERSIONS, cached, encode_reading
from scripts.cn_public_reports import resolve


SOURCE = "d3cd699bff465defd78a3b0595a265ee58c0865552e10900005876f56fc85f6c"
LENGTHS = "2297e610e05f22878e7c4c9b9e1480374ab5a32318cc921abc2f3635917bd4c7"
LONG = {
    "finalpage/2013-12-31/63435906.PDF": [
        "19b9f442c46463cf432ce178cdc4c83bee7e9f4a4e44895eb7e4400ed03afa4c", 630, "offering", False],
    "finalpage/2014-01-08/63464906.PDF": [
        "240941aafd51a206650ef66e78353bd6053dcc73417e60f9ab8dbe93cd64daf9", 1118, "offering", True],
    "finalpage/2014-01-09/63468195.PDF": [
        "9f2505ba2791215884bc14a76be6017024b947740685ca7e5245b20c9954f1e9", 633, "offering", False],
    "finalpage/2014-08-20/1200142679.PDF": [
        "da7db9951e1d5288416cf7e4a8c8f98d74f1675d12a681a7766c86b89ddfe0ce", 728, "offering", False],
    "finalpage/2016-06-07/1202359700.PDF": [
        "5882a8e6cea38d9fa04d6de1fbd6369f8bce8ee9249632b5d86adae4021e94a1", 651, "offering", False],
}
BLOCK = 128
ENGINES = ("pdfium", "pypdf")
SPECIAL = "lead-long44"


def ranges(count):
    require(type(count) is int and 600 < count <= 1118, "Unexpected long filing")
    return [(n, min(n + BLOCK, count)) for n in range(0, count, BLOCK)]


def block(path, engine, first, last, entry):
    import pypdf
    import pypdfium2

    require([str(pypdfium2.PYPDFIUM_INFO), pypdf.__version__] == VERSIONS, "Different reading tools")
    _, count, _, flag = entry
    require(engine in ENGINES and (first, last) in ranges(count), "Unexpected page range")
    text, issues = [], []
    if engine == "pdfium":
        doc = pypdfium2.PdfDocument(str(path))
    else:
        doc = pypdf.PdfReader(str(path), strict=False)
    try:
        if engine == "pdfium":
            require(len(doc) == count, "Different document length")
        else:
            require(len(doc.pages) == count and bool(doc.is_encrypted) == flag, "Changed page tree")
        for index in range(first, last):
            try:
                if engine == "pdfium":
                    page = doc[index]
                    try:
                        content = page.get_textpage()
                        try:
                            body = content.get_text_bounded()
                        finally:
                            content.close()
                    finally:
                        page.close()
                else:
                    body = doc.pages[index].extract_text()
                text.append(body.replace("\r\n", "\n").replace("\r", "\n"))
            except Exception as exc:
                issues.append([index + 1, type(exc).__name__])
                text.append("")
    finally:
        doc.close()
    return text, issues


def original(first, entry):
    require(first["source"] == entry[0] and first["readers"] == VERSIONS
            and first["pages"] == {k: [] for k in ENGINES}
            and first["issues"] == {k: [[0, "DataQualityError"]] for k in ENGINES},
            "First reading was different")


def inspect(item, first, entry):
    original(first, entry)
    require(item["initial"] == pin(first) and item["source"] == entry[0]
            and item["readers"] == VERSIONS and item["lengths"] == LENGTHS
            and set(item["pages"]) == set(item["issues"]) == set(ENGINES), "Wrong source or readers")
    for name, pages in item["pages"].items():
        require(len(pages) == entry[1] and all(type(x) is str for x in pages)
                and all(type(i) is int and 1 <= i <= entry[1] and e for i, e in item["issues"][name]),
                "Incomplete supplemental reading")
    return item, pin(item)


def supplement(path, file, initial, root, *, refresh=False, progress=False):
    require(pin(LONG) == LENGTHS and path in LONG and digest(file) == LONG[path][0], "Unregistered long attachment")
    entry = LONG[path]
    original(initial, entry)
    name = root / SPECIAL / (entry[0] + ".json.gz")
    if refresh or not name.exists():
        item = dict(source=entry[0], lengths=LENGTHS, initial=pin(initial), readers=VERSIONS, pages={}, issues={})
        for engine in ENGINES:
            texts, errors = [], []
            for start, stop in ranges(entry[1]):
                pages, events = block(file, engine, start, stop, entry)
                require(len(pages) == stop - start and all(start < i <= stop for i, e in events),
                        "Missing or displaced page")
                texts.extend(pages)
                errors.extend(events)
                if progress:
                    print("long", path, engine, stop, len(errors), flush=True)
            item["pages"][engine] = texts
            item["issues"][engine] = errors
        body, raw = encode_reading(item)
        inspect(item, initial, entry)
        require(digest(file) == entry[0], "Changed original")
        if not name.exists():
            require(shutil.disk_usage(root).free > 21 * 2**30, "Preserve working space")
            name.parent.mkdir(exist_ok=True, parents=True)
            tmp = name.with_suffix(".partial")
            with tmp.open("xb") as stream:
                stream.write(gzip.compress(raw, compresslevel=4, mtime=0))
            tmp.replace(name)
        require(json.loads(gzip.decompress(name.read_bytes())) == body, "Different readings on replay")
    data = json.loads(gzip.decompress(name.read_bytes()))
    item, proof = inspect(data["data"], initial, entry)
    require(data["proof"] == proof, "Changed supplemental text")
    return item, proof


def report(base, root, *, refresh=False, progress=False):
    refs = ledger(base, "additional")
    require(pin(refs) == SOURCE and pin(LONG) == LENGTHS, "Different long scope")
    rows = {}
    for path, entry in sorted(LONG.items()):
        file, sha = resolve(path, site(base, "additional"))
        require(sha == refs[path][0] == entry[0], "Different long filing")
        first, original_key = cached(file, sha, root / "comparative")
        item, proof = supplement(path, file, first, root, refresh=refresh, progress=progress)
        rows[path] = [original_key, proof, entry[1], len(ranges(entry[1])),
                      [sum(not s.strip() for s in item["pages"][k]) for k in ENGINES],
                      [len(item["issues"][k]) for k in ENGINES]]
    return dict(proof=pin(rows), rows=rows, pages=sum(r[2] for r in rows.values()),
                blocks_per_reader=sum(r[3] for r in rows.values()), provider_values_used=False, **LOCKS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--root", type=Path, required=True)
    cli.add_argument("--refresh", action="store_true")
    cli.add_argument("--progress", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
