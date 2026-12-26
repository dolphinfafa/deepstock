"""Two native PDF text readings on each collecting host. Cache only private evidence."""
from __future__ import annotations

import gzip
import json
import logging

from deepstock.data.store import digest
from scripts.report_cn_correction_evidence import pin
from scripts.report_cn_statement_evidence import require

VERSIONS = ["5.16.1", "7.4.2"]


def extract(path):
    import pypdf
    import pypdfium2

    require([str(pypdfium2.PYPDFIUM_INFO), pypdf.__version__] == VERSIONS, "Different text libraries")
    logging.getLogger("pypdf").setLevel(logging.ERROR)
    pages, issues = {}, {}
    for label in ("pdfium", "pypdf"):
        text, errors = [], []
        try:
            doc = pypdfium2.PdfDocument(str(path)) if label == "pdfium" else pypdf.PdfReader(str(path), strict=False)
            try:
                count = len(doc) if label == "pdfium" else len(doc.pages)
                require(1 <= count <= 600, "Unexpected PDF length")
                for number in range(count):
                    try:
                        if label == "pdfium":
                            page = doc[number]
                            try:
                                content = page.get_textpage()
                                try:
                                    raw = content.get_text_bounded()
                                finally:
                                    content.close()
                            finally:
                                page.close()
                        else:
                            raw = doc.pages[number].extract_text()
                        text.append(raw.replace("\r\n", "\n").replace("\r", "\n"))
                    except Exception as exc:
                        errors.append([number + 1, type(exc).__name__])
                        text.append("")
            finally:
                doc.close()
        except Exception as exc:
            errors.append([0, type(exc).__name__])
        pages[label], issues[label] = text, errors
    return dict(pages=pages, issues=issues, readers=VERSIONS)


def cached(file, version, folder, *, refresh=False):
    require(digest(file) == version, "Different original bytes")
    path = folder / (version + ".json.gz")
    if not path.exists() or refresh:
        item = dict(extract(file), source=version)
        body = dict(data=item, proof=pin(item))
        raw = json.dumps(body, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()
        if not path.exists():
            folder.mkdir(parents=True, exist_ok=True)
            tmp = path.with_suffix(".tmp")
            with tmp.open("xb") as out:
                out.write(gzip.compress(raw, compresslevel=4, mtime=0))
            tmp.replace(path)
        require(json.loads(gzip.decompress(path.read_bytes())) == body, "Native text differed on replay")
        return item, body["proof"]
    record = json.loads(gzip.decompress(path.read_bytes()))
    item = record["data"]
    require(pin(item) == record["proof"] and item["source"] == version and item["readers"] == VERSIONS,
            "Unverified text capture")
    return item, record["proof"]


def prepare(entries, folder, *, refresh=False, progress=False):
    observed, counts = {}, dict(documents=0, pages=0, unequal=0, issues=0)
    for name, (file, version) in sorted(entries.items()):
        item, output = cached(file, version, folder, refresh=refresh)
        lengths = [len(pages) for pages in item["pages"].values()]
        counts["documents"] += 1
        counts["pages"] += max(lengths)
        counts["unequal"] += int(len(set(lengths)) > 1)
        counts["issues"] += int(any(item["issues"].values()))
        observed[name] = output
        if progress and (len(observed) == 1 or len(observed) % 25 == 0):
            print(json.dumps(counts), flush=True)
    return dict(counts, texts=pin(observed))
