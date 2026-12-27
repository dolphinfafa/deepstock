"""Read every shared blank page in the fixed 228-document inventory with original-host OCR only."""
from __future__ import annotations

import argparse
import base64
import gzip
from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess

from deepstock.data.store import digest
from scripts.capture_cn_comparative_leads import AREAS, DEFAULT, FOLDER_NAME, ROOT, check, pin, require, site
from scripts.cn_comparative_gaps import LOCKS, load
from scripts.cn_document_ocr import lines_from_tsv, recognize, run
from scripts.cn_prior_text import VERSIONS
from scripts.cn_public_reports import resolve
from scripts.report_cn_advanced_scan import COMMAND


LOCATIONS = {
    "server": "f97d7554641d8dc780da62c60a0d947a86ba5f746e027c2756ef213ee5f9ac64",
    "previous": "35a530e84c57d890e17eef89288b8ca8654e542909e91cf56683a35cd283d593",
    "additional": "2b2a1c9bdb6808b123c14fdc990bf4482f97bfc36b592a369516be71cbc30216",
}
BLANK = {
    "server": "68ef9280c6ac1271aa8bd6a8b3aae77edd3aca9fc6d8a404f0428d948cf8a972",
    "previous": "c1bc008ac0ff4aabedd316764a8f15c175ace0838005ce3560945ff7aa8f7fa4",
    "additional": "b660f0ee4ea4b26058b9b2ab1048821643458473530e15289ec9389dcb80821c",
}
PAGES = "private-lead-images"
SCALE = 2.8
BATCH = 4


def schedule(base, group):
    top = base / ROOT / FOLDER_NAME
    reg = load(top / "lead-locations", LOCATIONS[group])
    loc = load(top / "private-locations", reg["locations"])
    rows = check(group, json.loads((top / (group + ".json")).read_bytes()))
    require(loc["group"] == group == reg["group"] and loc["records"].keys() == reg["records"].keys() == rows.keys()
            and not reg["provider_values_used"] and not loc["provider_values_used"], "Source mismatch")
    pages = {}
    for path, data in sorted(loc["records"].items()):
        primary = reg["records"][path]
        pp = data["pdfium"]["blank"]
        require(pin(data) == primary["locations"] and data["pypdf"]["blank"] == pp
                and len(pp) == primary["empty"] and pp == sorted(set(pp)), "Changed blank scope")
        if pp:
            require(1 <= pp[0] <= pp[-1] <= primary["pages"], "Invalid scan list")
            pages[path] = [primary["source"], primary["pages"], pp]
    require(pin(pages) == BLANK[group], "Different page inventory")
    return pages


def engine(group):
    if group == "server":
        return ["tesseract", run(["tesseract", "--version"]).splitlines()[0].decode("ascii"), 240, "chi_sim+eng", 6]
    import pypdfium2

    require(str(pypdfium2.PYPDFIUM_INFO) == VERSIONS[0], "Changed rendering library")
    return ["Windows.Media.Ocr", VERSIONS[0], pin(COMMAND), SCALE]


def image(page):
    import pypdfium2 as renderer

    side = max(page.get_width(), page.get_height())
    scale = min(SCALE, 4095.0 / side)
    bitmap = page.render(scale=scale, force_bitmap_format=renderer.raw.FPDFBitmap_BGRA)
    try:
        w, h = bitmap.width, bitmap.height
        require(bitmap.stride == w * 4 and max(w, h) <= 4096 and min(w, h) >= 1, "Unsupported layout")
        raw = bytes(bitmap.buffer)
        return scale, sha256(raw).hexdigest(), f"{w} {h} ".encode() + base64.b64encode(raw) + b"\n"
    finally:
        bitmap.close()


def windows(frames):
    require(1 <= len(frames) <= BATCH, "Unexpected batch")
    run_ocr = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", COMMAND],
                             input=b"".join(frames), timeout=135, check=True, capture_output=True)
    result = [json.loads(line) for line in run_ocr.stdout.decode("utf-8-sig").split("\n") if line.strip()]
    require(len(result) == len(frames) and all(type(v) is list for v in result), "Missing page")
    return result


def record(scale=None, raster=None, words=None, error=None, retry=None):
    return dict(scale=scale, image=raster, words=words or [], error=error, retry=retry)


def desktop(doc, numbers):
    batch, rows = {}, {}
    for number in numbers:
        try:
            page = doc[number - 1]
            try:
                batch[number] = image(page)
            finally:
                page.close()
        except Exception as exc:
            rows[number] = record(error=type(exc).__name__)
    if batch:
        try:
            data = windows([b[2] for b in batch.values()])
            rows.update({k: record(*batch[k][:2], words) for k, words in zip(batch, data, strict=True)})
        except Exception as exc:
            retry = type(exc).__name__
            for key, (scale, raster, payload) in batch.items():
                try:
                    rows[key] = record(scale, raster, windows([payload])[0], retry=retry)
                except Exception as err:
                    rows[key] = record(scale, raster, error=type(err).__name__, retry=retry)
    require(rows.keys() == set(numbers), "Incomplete images")
    return rows


def server(file, numbers):
    rows = {}
    for number in numbers:
        try:
            raster, raw = recognize(file, number)
            rows[number] = record(240, raster, lines_from_tsv(raw))
        except Exception as exc:
            rows[number] = record(240, error=type(exc).__name__)
    return rows


def verify(obj, expected):
    require(set(obj) == {"proof", "data"} and obj["proof"] == pin(obj["data"])
            and obj["data"]["ref"] == expected, "Different image evidence")
    row = obj["data"]["result"]
    require(set(row) == {"scale", "image", "words", "error", "retry"}
            and (row["error"] or row["image"] and len(row["image"]) == 64)
            and not (row["error"] and row["words"]) and isinstance(row["words"], list)
            and all(isinstance(line, list) and all(len(w) == (6 if expected[0] == "server" else 5)
                    and isinstance(w[-1], str) for w in line) for line in row["words"]), "Broken page evidence")
    return row, obj["proof"]


def receipt(root, expected, result=None):
    label = root / (pin(expected) + ".json.gz")
    if result is not None:
        data = dict(ref=expected, result=result)
        obj = dict(data=data, proof=pin(data))
        verify(obj, expected)
        if not label.exists():
            content = json.dumps(obj, sort_keys=True, ensure_ascii=True, separators=(",", ":")).encode()
            tmp = label.with_suffix(".partial")
            with tmp.open("xb") as stream:
                stream.write(gzip.compress(content, mtime=0, compresslevel=4))
            tmp.replace(label)
    row, key = verify(json.loads(gzip.decompress(label.read_bytes())), expected)
    require(result is None or result == row, "Different OCR")
    return row, key


def work(base, group, *, capture=False, progress=False, part=0, parts=1):
    require(type(parts) is int and 1 <= parts <= 4 and type(part) is int and 0 <= part < parts, "Bad partition")
    pages, version = schedule(base, group), engine(group)
    root = base / ROOT / FOLDER_NAME / PAGES / group
    if capture:
        root.mkdir(exist_ok=True, parents=True)
    count, missing, errors, replay, rows = 0, 0, 0, 0, {}
    for path, (sha, length, pp) in pages.items():
        file, source = resolve(path, site(base, group))
        require(source == sha == digest(file), "Different image source")
        ids = [n for n in pp if (n - 1) % parts == part]
        refs = {n: [group, path, sha, length, n, version] for n in ids}
        pending = [n for n in ids if not (root / (pin(refs[n]) + ".json.gz")).exists()]
        require(capture or not pending, "OCR collection incomplete")
        doc = None
        if pending and group != "server":
            import pypdfium2

            doc = pypdfium2.PdfDocument(str(file))
        try:
            require(doc is None or len(doc) == length, "Changed physical pages")
            for start in range(0, len(pending), BATCH):
                require(shutil.disk_usage(base).free > (12 if group == "server" else 20) * 2**30, "Working reserve")
                chunk = pending[start:start + BATCH]
                found = server(file, chunk) if group == "server" else desktop(doc, chunk)
                for n in chunk:
                    receipt(root, refs[n], found[n])
                if progress and (not start or start % 40 == 0):
                    print("images", group, part, count + start + len(chunk), flush=True)
        finally:
            if doc is not None:
                doc.close()
        require(digest(file) == sha, "Input changed while reading")
        if ids:
            rows[path] = []
        for n in ids:
            row, key = receipt(root, refs[n])
            count += 1
            errors += int(bool(row["error"]))
            missing += int(not row["words"] and not row["error"])
            replay += int(bool(row["retry"]))
            rows[path].append([n, key])
    return dict(proof=pin(rows), schedule=BLANK[group], group=group, part=part, parts=parts,
                pages=count, blank=missing, errors=errors, retries=replay, provider_values_used=False, **LOCKS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("group", choices=sorted(AREAS))
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--capture", action="store_true", help="Run local OCR on the registered blanks only")
    cli.add_argument("--part", type=int, default=0)
    cli.add_argument("--parts", type=int, default=1)
    cli.add_argument("--progress", action="store_true")
    print(json.dumps(work(**vars(cli.parse_args())), sort_keys=True))
