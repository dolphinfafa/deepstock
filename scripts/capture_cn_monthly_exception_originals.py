"""Verify public exception receipts against a fixed server inventory. The CLI is offline."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

import httpx

from scripts.capture_cn_monthly_listing_files import _command_lock, capture, validate
from scripts.report_cn_monthly_listing_title_coverage import paths, resolve
from scripts.report_cn_monthly_name_exceptions import (
    DEFAULT, GUARDS, OLDER, PROOF as DIRECTORY, ROOT, STOCK, load, persist, pin, require,
)


ROWS = "04429bf7fc4c56f09b50f815f61b382e4fd5942d82e2273a9c414623e89d9d18"
HELD = "4712b9c90bb5f29236f9b776da402cf8eac0ed562e4449e01660ee59210081ed"
SERVER = "3109c8b15bd412ece09a9e8940d85446ed0fd14068a4edd88313d87b7d48fea5"
MISSING = "8c9060fc0a55865a08fd783a3f0ebc3f408eaf8f183cd51dfa9e22fdd5450820"
PROOF = "ee0024dae2c5f58414096c081978434c2746ab63cc27eef11660d6a787391821"
FOLDER = "exception-documents"
TOTAL = 512 * 2**20


def subjects(base):
    folder = base / ROOT / "focused-issuers"
    previous = load(folder, OLDER)["records"]
    latest = load(folder, DIRECTORY)["records"]
    group = previous + [t for r in latest for t in r["entries"]
                        if r["code"] != STOCK or any(s in t["label"] for s in ("\u8bc1\u5238\u4ee3\u7801", "\u505c\u590d\u724c"))]
    require(len({v["path"] for v in group}) == len(group) == 108 and len({v["code"] for v in group}) == 13
            and sum(t["cancelled"] for t in group) == 11 and pin(group) == ROWS, "Different public headings")
    return group


def copies(base):
    folders = paths(base)
    return {row["path"]: hit[1] for row in subjects(base) if (hit := resolve(row["path"], folders))}


def server_doc(base):
    held = copies(base)
    require(len(held) == 13 and pin(held) == HELD, "Different prior files")
    return dict(inputs=[OLDER, DIRECTORY, ROWS], host="server", copies=held, **GUARDS)


def queue(base):
    held = load(base / ROOT / "exception-server", SERVER)
    require(pin(held["copies"]) == HELD and not copies(base), "Different cross-host receipt")
    todo = [row["path"] for row in subjects(base) if row["path"] not in held["copies"]]
    require(len(todo) == len({Path(p).stem for p in todo}) == 95, "Wrong exception file count")
    return todo


STEPS = (1, 10, 95)


def verify(base, stop, *, client=None, progress=False):
    require(stop in STEPS, "Unknown exception stage")
    todo = queue(base)
    require(pin(todo) == MISSING, "Changed file order")
    folder = base / ROOT / FOLDER
    observed, used, end = [], 0, None
    for i, path in enumerate(todo[:stop]):
        file = folder / "pdf" / path.split("/")[-1].lower()
        receipt = file.with_suffix(".json")
        ledger = folder / "attempts" / (pin(path)+".json")
        if not receipt.is_file():
            capture(folder, path, i, client, used, ledger, file, cap=TOTAL)
        now, meta = json.loads(ledger.read_bytes()), json.loads(receipt.read_bytes())
        end = validate(now, meta, path, i, used, end)
        require(resolve(path, [folder]) == (file, meta["sha256"]) and meta["verified"] and meta["status"] == 200
                and file.stat().st_size == meta["nbytes"] and used <= TOTAL-meta["nbytes"],
                "Unverified supplementary receipt")
        with file.open("rb") as pdf:
            require(pdf.read(5) == b"%PDF-", "Wrong public document")
            pdf.seek(max(0, meta["nbytes"]-2048))
            require(b"%%EOF" in pdf.read(), "Incomplete public document")
        used += meta["nbytes"]
        observed.append(dict(path=path, start=now["start"], read=meta["received_at"], receipt=meta["sha256"],
                             proof=pin(meta), size=meta["nbytes"]))
        if progress and (i == 0 or (i+1) % 10 == 0 or i+1 == stop):
            print(i+1, used, flush=True)
    if stop == 95:
        require({p.stem for p in (folder/"attempts").glob("*.json")} == {pin(p) for p in todo}
                and {p.name for p in (folder/"pdf").iterdir()} ==
                {Path(p).stem.lower()+suffix for p in todo for suffix in (".json", ".pdf")},
                "Unmatched exception file")
    return dict(host="quantitative", inputs=[ROWS, SERVER, MISSING], records=observed, stop=stop,
                nbytes=used, **GUARDS)


def collect(base, stop):
    folder = base / ROOT / FOLDER
    require(stop in STEPS and not (folder/"refused.json").exists(), "Wrong scope or past refusal")
    with _command_lock(folder, "exceptions") as acquired:
        require(acquired, "Another exception check")
        if stop != 1:
            verify(base, STEPS[STEPS.index(stop)-1])
        with httpx.Client(trust_env=False, follow_redirects=False) as client:
            return verify(base, stop, client=client, progress=True)


def report(base=DEFAULT.parent, *, host, save=False):
    require(host in ("server", "quantitative"), "Unknown collection role")
    group = subjects(base)
    if host == "server":
        doc, tag, target = server_doc(base), SERVER, "exception-server"
    else:
        doc, tag, target = verify(base, 95), PROOF, "exception-originals"
    require(pin(doc) == tag, "Changed exception evidence")
    if save:
        require(persist(base / ROOT / target, doc) == tag, "Different saved verification")
    return dict(proof=tag, issues=Counter(r["code"] for r in group), **GUARDS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--host", choices=("server", "quantitative"), required=True)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
