"""Reconcile published correction columns offline. Read the pinned C1 development archive only."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import csv
import gzip
from hashlib import sha256
import json
from pathlib import Path
import re
import unicodedata

from scripts.report_cn_statement_evidence import (
    DEFAULT, GAP_SHA, TABLE, URL, filings, gap_archive, require, text_sha256, verify_pdf,
)

COLUMNS = TABLE.with_name("cn-correction-columns-20261225.csv")
COLUMN_SHA = "25f4ecb999317cffb83403450f617b4aae3f27c709617f0df9455ad2f06e6c57"
INDEX_SHA = "59586c7b5fb14ed9634d82660ef58c08184400906166a785d084074c7939fe34"
PRIMARY = "9feab54a0369699e54b7426dda11a99c102e62a641685897ceac6d6afb787a86"
SECONDARY = "f0ac9d166710e4818a02a00b72698dfd2ca347cff4274bae725780ea594f06f1"
DOCS = "d06dad1984f1870290f82ec89229a048d554768a736e0e1d14df25a5b26713bd"
MONEY = re.compile(r"(?<![\d,.\-])(-?)([1-9]\d{0,2}(?:,\d{3})+|[1-9]\d{3,})\.(\d{2})(?![\d%])")


def pin(data):
    payload = json.dumps(data, ensure_ascii=True, separators=(",", ":"), sort_keys=True) + "\n"
    return sha256(payload.encode()).hexdigest()


def values(line):
    """Keep explicit signed, full-precision tokens. Ignore abbreviated and ambiguous numbers."""
    line = unicodedata.normalize("NFKC", line).replace("\u2212", "-")
    for m in MONEY.finditer(line):
        if not m[1] and re.search(r"[(-]\s*$", line[:m.start()]):
            continue
        yield int(m[2].replace(",", "") + m[3]) * (-1 if m[1] else 1)


def amount(value):
    return sha256(str(value).encode("ascii")).hexdigest()


def verify_columns(line, old, new, after):
    """Reviewed layouts have before, after, delta or before, delta, after in that order."""
    tokens = list(values(line))
    require(after in (2, 3) and len(tokens) == 3 and old and new and old != new, "Ambiguous correction line")
    before, revised, change = tokens[0], tokens[after - 1], tokens[4 - after]
    require(amount(before) == old and amount(revised) == new and before + change == revised,
            "Correction arithmetic or linkage failed")


def read_checks(path=COLUMNS):
    require(text_sha256(path) == COLUMN_SHA, "Unreviewed correction columns")
    with path.open(encoding="ascii", newline="") as source:
        rows = list(csv.DictReader(source))
    keys = {(r["symbol"], r["period"], r["publication"]) for r in rows}
    require(len(keys) == len(rows) == 13 and len({r["source"] for r in rows}) == 12,
            "Different correction review")
    return rows


def candidates(evidence, directory):
    """Verify the publication date, issuer, document, and retained text together."""
    pins = []
    for batch, expected in [("selected", PRIMARY), ("secondary", SECONDARY)]:
        rows = json.loads((evidence / ("correction-" + batch + ".json")).read_bytes())
        require(pin(rows) == expected, "Different correction file list")
        for r in rows:
            path = r["path"]
            key = r["code"] + "/" + r["day"]
            require(path[10:20].replace("-", "") == r["day"] and any(
                doc["secCode"] == r["code"][:6] and doc["adjunctUrl"] == path for doc in directory[key]),
                "Notice outside the issuer and date query")
            meta = json.loads((evidence / "pdf" / Path(path).with_suffix(".json").name).read_bytes())
            verify_pdf({"source": URL + path, "document_sha256": meta["sha256"]}, evidence)
            raw = gzip.decompress((evidence / "layout" / (meta["sha256"] + ".txt.gz")).read_bytes())
            pins.append([path, meta["sha256"], sha256(raw).hexdigest()])
            yield batch, key, URL + path, raw.decode("utf-8").split("\f")
    require(pin(pins) == DOCS, "Different PDF or page layout")


def compare_rows(pages, old, new):
    """A same-line coincidence alone does not establish the meaning of a column."""
    if not old or not new or old == new:
        return False
    for page in pages:
        for line in page.splitlines():
            tokens = {amount(n) for n in values(line)}
            if old in tokens and new in tokens:
                return True
    return False


def correction_requests(original, dated, directory):
    requested = defaultdict(dict)
    for code, periods in dated.items():
        for period, versions in periods.items():
            first = original.get((code, period), {})
            for day, numbers in versions.items():
                if day == first.get("publication"):
                    continue
                require(len(numbers) == 1 and numbers[0], "Ambiguous dated amount")
                requested[code + "/" + day][period] = first.get("amount_sha256"), numbers[0]
    require(requested.keys() == directory.keys(), "Unmatched date searches")
    return requested


def investigate(original, dated, directory, documents, checks):
    requested = correction_requests(original, dated, directory)
    seen = set()
    pairs, covered, counts = defaultdict(set), defaultdict(set), Counter()
    for batch, key, url, pages in documents:
        counts[batch] += 1
        counts["short_text"] += sum(map(len, pages)) < 300
        for period, (old, new) in requested[key].items():
            covered[batch].add((key, period))
            if compare_rows(pages, old, new):
                pairs[batch].add((key, period))
        for r in checks:
            if r["source"] != url:
                continue
            require(batch == "selected" and key == r["symbol"] + "/" + r["publication"],
                    "Incorrect correction source")
            period = r["period"]
            p, n = int(r["page"]), int(r["line"])
            require(p >= 1 and n >= 1 and (key, period) not in seen, "Invalid review coordinates")
            line = pages[p - 1].splitlines()[n - 1]
            verify_columns(line, *requested[key][period], int(r["after_column"]))
            seen.add((key, period))
    require(len(seen) == len(checks), "Missing correction checks")
    all_pairs = pairs["selected"] | pairs["secondary"]
    return {"issuer_dates": len(requested), "dated_periods": sum(map(len, requested.values())),
            "nonempty_searches": sum(bool(d) for d in directory.values()), "documents": dict(counts),
            "first_pass_covered": len(covered["selected"]), "first_pass_same_line": len(pairs["selected"]),
            "additional_covered": len(covered["secondary"] - covered["selected"]),
            "additional_same_line": len(all_pairs - pairs["selected"]), "combined_same_line": len(all_pairs),
            "column_checks": len(seen), "input_changes": 0, "holdout_locked": True, "returns_evaluated": False}


def report(root, evidence, pages=TABLE, columns=COLUMNS):
    missing, dated = gap_archive(root)
    require(pin([missing, dated]) == GAP_SHA, "Different development gaps")
    directory = json.loads((evidence / "other-index.json").read_bytes())
    require(pin(directory) == INDEX_SHA, "Changed search results")
    return investigate(filings(pages), dated, directory, candidates(evidence, directory), read_checks(columns))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=DEFAULT)
    parser.add_argument("--evidence", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(report(args.root, args.evidence), sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
