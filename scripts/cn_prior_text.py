"""Two native PDF text readings on each collecting host. Cache only private evidence."""
from __future__ import annotations

import gzip
import json
import logging

from deepstock.data.store import digest
from scripts.report_cn_correction_evidence import pin
from scripts.report_cn_statement_evidence import require

VERSIONS = ["5.16.1", "7.4.2"]


def extract(path, *, limit=None):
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
                for number in range(count if limit is None else min(limit, count)):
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


def encode_reading(item):
    """Keep lone UTF-16 code points from malformed font mappings. Flag the affected pages."""
    def packet():
        return dict(data=item, proof=pin(item))

    body = packet()
    text = json.dumps(body, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    try:
        return body, text.encode("utf-8")
    except UnicodeEncodeError:
        pass
    found = False
    for reader, pages in item["pages"].items():
        for number, page in enumerate(pages, 1):
            try:
                page.encode("utf-8")
            except UnicodeEncodeError:
                found = True
                issue = [number, "UnpairedSurrogate"]
                if issue not in item["issues"][reader]:
                    item["issues"][reader].append(issue)
    require(found, "Invalid text outside a page")
    body = packet()
    raw = json.dumps(body, sort_keys=True, ensure_ascii=True, separators=(",", ":")).encode("ascii")
    require(json.loads(raw) == body, "Lossy PDF text serialization")
    return body, raw


def cached(file, version, folder, *, refresh=False):
    require(digest(file) == version, "Different original bytes")
    path = folder / (version + ".json.gz")
    if not path.exists() or refresh:
        item = dict(extract(file), source=version)
        body, raw = encode_reading(item)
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


def expand_legacy_streams(reader):
    """Use the long FlateDecode spelling on the in-memory objects only."""
    from pypdf.generic import NameObject

    def expand(obj):
        stream = obj.get_object()
        if stream.get("/Filter") != "/Fl" or stream.get("/DecodeParms") is not None:
            return 0
        stream[NameObject("/Filter")] = NameObject("/FlateDecode")
        return 1

    changed = 0
    for page in reader.pages:
        contents = page.get("/Contents")
        if contents is not None:
            items = contents.get_object()
            for obj in items if isinstance(items, list) else [items]:
                changed += expand(obj)
        if "/Resources" not in page:
            continue
        fonts = page["/Resources"].get("/Font")
        if fonts is not None:
            for font in fonts.get_object().values():
                mapping = font.get_object().get("/ToUnicode")
                if mapping is not None:
                    changed += expand(mapping)
    return changed


def expanded_pages(path):
    """Supplement only. Normalize legacy /Fl in local page and font objects and retain the first failed read."""
    import pypdf

    pages = []
    with pypdf.PdfReader(str(path), strict=False) as reader:
        if reader.is_encrypted:
            return None
        changed = expand_legacy_streams(reader)
        if not changed:
            return None
        for page in reader.pages:
            pages.append(page.extract_text().replace("\r\n", "\n").replace("\r", "\n"))
    return dict(pages=pages, changed=changed)


def supplement(file, item):
    errors = item["issues"]
    if errors["pdfium"] or not errors["pypdf"] or any(e != "DeprecationError" for _, e in errors["pypdf"]):
        return None
    require(digest(file) == item["source"], "Different legacy input")
    try:
        output = expanded_pages(file)
    except Exception as exc:
        return dict(outcome=type(exc).__name__)
    if not output:
        return dict(outcome="unsupported")
    pages = output["pages"]
    require(len(pages) == len(item["pages"]["pypdf"]) == len(item["pages"]["pdfium"])
            and digest(file) == item["source"], "Changed legacy PDF or pagination")
    missing = {k for k, _ in errors["pypdf"]}
    if any(a != b and i not in missing for i, (a, b) in enumerate(zip(item["pages"]["pypdf"], pages), 1)):
        return dict(outcome="different_original")
    return dict(outcome="expanded", pages=pages, changed=output["changed"], proof=pin(output))
