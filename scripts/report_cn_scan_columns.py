"""Measure paired layout support on five C1 scans without admitting digits located by a prior search."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re

from scripts.cn_document_ocr import page_rows
from scripts.cn_primary_locations import PARENT, SHARE, amount, norm, signed
from scripts.cn_scan_rows import (
    AUDIT, BANDS, COLUMNS, DESTINATION, DOCUMENTS, LABELS, ROW_REGISTER, headings, load, local_rows, pin, require,
)
from scripts.report_cn_other_readings import DEFAULT, SAFETY, persist

FIRST = "6f0bed05d54257e1581949131188d0f98c42ca20b3287ca3e53991d8f1063331"
REPEAT = "38397eb0bd5b02d8dc4189235b12760b80987217d78ada4b463a7d8419332a56"
EVIDENCE = "bd4968278d57b3fd8396c0858bdb15579ae8b26a10890b3436f06290349f6f24"
CASES = {
    "63013640": ("2013\u534a\u5e74\u5ea6\u62a5\u544a", "\u672c\u62a5\u544a\u671f", "\u4e0a\u5e74\u540c\u671f", "\u672c\u671f\u91d1\u989d", "\u4e0a\u671f\u91d1\u989d"),
    "63200114": ("2013\u5e74\u7b2c\u4e09\u5b63\u5ea6\u62a5\u544a", "\u5e74\u521d\u81f3\u62a5\u544a\u671f\u672b", "\u5e74\u521d\u81f3\u62a5\u544a\u671f\u672b\u6bd4\u4e0a\u5e74\u540c\u671f\u589e\u51cf", "\u672c\u671f\u91d1\u989d", "\u4e0a\u671f\u91d1\u989d"),
    "63944877": ("2014\u5e74\u7b2c\u4e00\u5b63\u5ea6\u62a5\u544a", "\u5e74\u521d\u81f3\u62a5\u544a\u671f\u672b", "\u4e0a\u5e74\u521d\u81f3\u4e0a\u5e74\u62a5\u544a\u671f\u672b", "\u672c\u671f\u91d1\u989d", "\u4e0a\u671f\u91d1\u989d"),
    "1200935270": ("2015\u5e74\u7b2c\u4e00\u5b63\u5ea6\u62a5\u544a", "\u5e74\u521d\u81f3\u62a5\u544a\u671f\u672b", "\u4e0a\u5e74\u521d\u81f3\u4e0a\u5e74\u62a5\u544a\u671f\u672b", "\u672c\u671f\u91d1\u989d", "\u4e0a\u671f\u91d1\u989d"),
    "1205545626": ("2018\u5e74\u7b2c\u4e09\u5b63\u5ea6\u62a5\u544a", "\u5e74\u521d\u81f3\u62a5\u544a\u671f\u672b", "\u5e74\u521d\u81f3\u62a5\u544a\u671f\u672b\u6bd4\u4e0a\u5e74\u540c\u671f\u589e\u51cf", "\u672c\u671f\u53d1\u751f\u989d", "\u4e0a\u671f\u53d1\u751f\u989d"),
}
CONTROL = {("63013640", 71): "\u6309\u4e2d\u56fd\u4f1a\u8ba1\u51c6\u5219", ("63013640", 85): "\u6309\u4e2d\u56fd\u4f1a\u8ba1\u51c6\u5219",
           ("63944877", 67): "\u5f52\u5c5e\u4e8e\u6bcd\u516c\u53f8\u6240\u6709\u8005\u7684\u7efc\u5408\u6536\u76ca\u603b\u989d"}
PLAIN = re.compile(r"-?[1-9][0-9]{0,2}(?:,[0-9]{3})+\.[0-9]{2}")
SPACED = re.compile(r"-?[1-9][0-9]{0,2}(?:, [0-9]{3})+\. [0-9]{2}")


def read_number(word):
    """Require a single complete signed cell. An alternate spacing convention has its own failure count."""
    raw = word.strip()
    mode = "plain" if PLAIN.fullmatch(raw) else "spaced" if SPACED.fullmatch(raw) else "failed"
    if mode == "failed":
        return dict(form=mode, token=None, negative=None)
    value = signed(raw.replace(" ", ""))
    require(len(value) == 1, "Invalid signed group")
    return dict(form=mode, token=amount(value[0]), negative=value[0] < 0)


def profile(base, code, page, area):
    locations = []
    for folder, dpi in ((base / DOCUMENTS / "ocr", 240), (base / DESTINATION / "labels", 230),
                        (base / DOCUMENTS / "sparse", 275)):
        rows = page_rows(folder, code, page)
        left, top, right, bottom = area
        words = [word for line in rows for word in line
                 if left <= (word[0]+word[2]/2)*275/dpi < right and top <= (word[1]+word[3]/2)*275/dpi < bottom]
        label = norm("".join(w[-1] for w in words))
        locations.append(dict(dpi=dpi, count=len(words), words=pin(words), owner=SHARE in label or PARENT in label))
    return locations


def placement(k, row, band):
    page, line, top, bottom, left, _, edge, *_ = band
    require([v["spec"]["dpi"] for v in row["clips"]] == [275, 400] and
            [row["hit"]["page"], row["hit"]["line"]] == [page, line], "Unmatched locations")
    label = CONTROL.get((k, line))
    role = "control" if label else "summary" if page == COLUMNS[k][0][0] else "statement"
    wanted = label or (SHARE if role == "summary" else PARENT)
    results = []
    for v in row["clips"]:
        reads = v["reads"]
        caption = norm(reads["label"]["text"])
        value = read_number(reads["number"]["text"])
        require(value["token"] is None or value["token"] == row["hit"]["token"], "Contradictory complete cell")
        results.append(dict(**value, label=caption.startswith(wanted) and
                            (role != "statement" or caption == PARENT),
                            context=wanted in norm(reads["context"]["text"]), currency="\u5143" in caption,
                            context_blank=not reads["context"]["text"].strip()))
    if label:
        require(all(r["label"] for r in results), "Control no longer distinguishable")
    return dict(page=page, line=line, region=[left, top, edge, bottom], role=role, flags=row["hit"]["flags"],
                readings=results, token=row["hit"]["token"], paired=all(r["form"] == "plain" for r in results),
                spaced=all(r["form"] == "spaced" for r in results), any_owner=bool(not label and any(
                    r["label"] for r in results)), both_owner=bool(not label and all(r["label"] for r in results)))


def header_cells(pair, current, other):
    require([v["spec"]["dpi"] for v in pair] == [275, 400] and all(len(v["reads"]) == 2 for v in pair),
            "Separate headings required")
    tests = []
    for obs in pair:
        left, right = [norm(w["text"]) for w in obs["reads"]]
        tests.append([left == current, right.startswith(other)])
    return tests


def headings_check(base, k, first, repeat):
    title, current, next_to, col, prior = CASES[k]
    summary, statement = (row[0] for row in COLUMNS[k])
    text = []
    for folder in (base / DOCUMENTS / "ocr", base / DESTINATION / "labels"):
        def whole(page):
            return norm("".join(w[-1] for row in page_rows(folder, k, page) for w in row))

        intro = whole(summary)
        header = whole(statement)
        scope = "\u5408\u5e76\u5e74\u521d\u5230\u62a5\u544a\u671f\u672b\u5229\u6da6\u8868" if "\u7b2c\u4e09\u5b63\u5ea6" in title else "\u5408\u5e76\u5229\u6da6\u8868"
        text.append(dict(title=title in intro, statement=scope in header, unit="\u5355\u4f4d:\u5143" in header,
                         cny="\u4eba\u6c11\u5e01" in header, punctuation="\u5355\u4f4d;\u5143" in header))
    initial = header_cells(first[:2], current, next_to)
    actual = header_cells(first[2:], col, prior)
    correction = header_cells(repeat, col, prior) if repeat else []
    return dict(whole=text, summary=initial, statement=actual, repeat=correction)


def conclusion(rows, header):
    unique = {r["role"]: r for r in rows if r["role"] != "control"}
    require(len([r for r in rows if r["role"] != "control"]) == 2 and set(unique) == {"summary", "statement"},
            "Missing single paired row")
    a, b = unique["summary"], unique["statement"]
    require(a["token"] == b["token"], "Different target tokens")
    first = all(any(all(z) for z in header[q]) for q in ("summary", "statement"))
    present = any(all(z) for z in header["summary"]) and any(all(z) for z in header["statement"] + header["repeat"])
    direct = all(r["paired"] for r in (a, b))
    words = all(r["any_owner"] for r in (a, b))
    no_flags = not (a["flags"] or b["flags"])
    whole = any(h["title"] and h["statement"] and h["unit"] for h in header["whole"])
    return dict(plain=direct, spaced=all(r["spaced"] for r in (a, b)), owners=words, clean_boxes=no_flags,
                original_headers=first, any_headers=present, currency_and_title=whole,
                linked=first and whole and direct and words and no_flags, comparable=False, searched=True)


def inspect(base):
    scans = local_rows(base)
    first, repeat = headings(base), headings(base, repeat=True)
    require([pin(scans), pin(first), pin(repeat)] == [ROW_REGISTER, FIRST, REPEAT], "Changed scan observations")
    positions = load(base / DESTINATION / "positions", AUDIT)
    checks = {}
    for k, readings in scans.items():
        rows = [placement(k, row, band) for row, band in zip(readings, BANDS[k], strict=True)]
        for row in rows:
            row["prior"] = profile(base, k, row["page"], row["region"])
        columns = headings_check(base, k, first[k], repeat.get(k))
        uses = [[r["code"], r["cutoff"], r["normal"], role] for r in positions["records"]
                for role, field in r["fields"].items() for p in field["paths"]["exact"]
                if Path(p).stem == k]
        checks[k] = dict(rows=rows, headings=columns, uses=uses, observations=conclusion(rows, columns))
    records = [r for s in checks.values() for r in s["rows"]]
    terms = [u for s in checks.values() for u in s["uses"]]
    require(len({tuple(u) for u in terms}) == len(terms) == 27 and sum(u[2] for u in terms) == 9,
            "Different original scan population")
    selected = [k for k, value in checks.items() if value["observations"]["linked"]]
    retained = [u for k in selected for u in checks[k]["uses"]]
    totals = dict(scans=len(checks), uses=len(terms), normal=sum(u[2] for u in terms), positions=len(records),
                  controls=sum(r["role"] == "control" for r in records),
                  plain=sum(r["paired"] for r in records), spaced=sum(r["spaced"] for r in records),
                  linked=len(selected), linked_uses=len(retained), linked_normal=sum(u[2] for u in retained),
                  blank_context=sum(v["context_blank"] for r in records for v in r["readings"]))
    return dict(inputs=[AUDIT, LABELS, ROW_REGISTER, FIRST, REPEAT], documents=checks, totals=totals, **SAFETY)


def report(base=DEFAULT, *, save=False):
    packet = inspect(base)
    require(pin(packet) == EVIDENCE, "Scan dispositions changed")
    if save:
        persist(base / DESTINATION / "columns", packet)
    return dict(proof=pin(packet), **packet["totals"], **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
