"""Tie the six outstanding manual readings to original dated filings without changing a decision."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.cn_contemporary_covers import opening
from scripts.cn_issuer_coordinates import geometry, money_cell
from scripts.cn_native_components import AREA, GOOD, selection
from scripts.cn_public_reports import resolve
from scripts.report_cn_component_catalog import DOCUMENTS, roots
from scripts.report_cn_correction_evidence import amount, pin
from scripts.report_cn_interim_comparisons import norm
from scripts.report_cn_native_components import REGISTER
from scripts.report_cn_native_layout import LAYOUT
from scripts.report_cn_native_review import read
from scripts.report_cn_statement_evidence import require

PROOF = "38b1c502c9d705167eec6b907b64cace45bc144a816e90c8282dd72021011447"
# Exact page and top left of each previously inspected parent-income cell. All values are signed fen.
PAGES = {
    "58593818": ("000806", "20100930", 71735107, (1, 403.20, 449.57), (8, 209.04, 735.17)),
    "59242262": ("000806", "20101231", -6059039586, (5, 403.92, 266.73), (116, 369.12, 442.85)),
    "59344148": ("000978", "20110331", -1651255069, (1, 295.68, 479.85), (10, 332.67, 558.16)),
    "60134472": ("000806", "20110930", 94302360, (1, 403.20, 475.01), (8, 209.04, 755.33)),
    "60629011": ("000511", "20111231", 3296203779, (6, 189.60, 698.17), (111, 403.50, 588.33)),
    "60900309": ("000996", "20111231", 3172183080, (5, 216.24, 205.67), (41, 381.36, 597.23)),
}


def at(seq, left, top, value):
    found = [w for w in seq if w.box()[:2] == [left, top]]
    require(len(found) == 1 and money_cell(found) == value, "Different printed value or position")
    return found[0].box()


def inspect(path, spec, native, layout, file):
    code, period, value, first, last = PAGES[Path(path).stem]
    require(spec["code"] == code and spec["period"] == period and amount(value) == spec["token"]
            and first[0] != last[0] and spec["named"] == [first[0], last[0]]
            and set(spec["named"]) <= set(spec["prior"]) and not native["contrary"]
            and spec["digest"] == native["source"] == layout["source"], "Different original term or dates")
    positions = {}
    for page, x, y in (first, last):
        seq = geometry(file, page, page)[page]
        require(page in {p[0] for p in native["readers"]["pdfium"]["positions"]},
                "Original reference not confirmed by PDFium")
        positions[str(page)] = dict(box=at(seq, x, y, value), page=pin([[w.box(), w.value] for w in seq]))
    errors = native["readers"]["pypdf"]["issues"]
    require(layout["evidence"]["issues"] == errors, "Different reader exceptions")
    if code == "000996":
        name = "\u4e2d\u56fd\u4e2d\u671f\u6295\u8d44\u80a1\u4efd\u6709\u9650\u516c\u53f8"
        require(layout["contrary"] and native["readers"]["pdfium"]["cover"]["legal"] == pin(name)
                and layout["evidence"]["cover"]["legal"] == pin(name * 2)
                and norm(opening(file, "-layout")[0]).startswith(name + "2011\u5e74\u5ea6\u62a5\u544a")
                and norm(opening(file, "-raw")[0]).startswith(name * 4)
                and not errors, "Unverified overprinted legal name")
        reason = "repeated_name"
    elif code == "000806":
        require(set(errors.values()) == {"DeprecationError"} and set(positions) <= set(errors),
                "Different unsupported streams")
        reason = "stream"
    else:
        require(not errors and native["cited"] == layout["fresh"] and len(native["cited"]) == 1,
                "Changed unreadable page evidence")
        reason = "single"
    return dict(source=spec["digest"], period=period, code=code, digest=amount(value), checks=positions, reason=reason)


def assemble(base):
    layout = read(base, "native-layout", LAYOUT)
    native = read(base, AREA, REGISTER)
    targets = selection(base)[0]
    failed, expected = set(), set()
    counts = Counter()
    for case, raw in zip(layout["cases"], native["cases"], strict=True):
        require((case["code"], case["cutoff"]) == (raw["code"], raw["cutoff"]), "Changed observation")
        if case["primary"] not in GOOD:
            continue
        paths = {p for p in raw["paths"].values() if not layout["records"][p]["clean"]
                 or max(len(layout["records"][p][k]) for k in ("old", "fresh")) < 2}
        require(bool(paths) != case["supplement"], "Different outstanding set")
        failed.update(paths)
        if paths:
            expected.add((case["code"], case["cutoff"]))
            counts.update(paths)
    require({Path(p).stem for p in failed} == set(PAGES) and len(failed) == len(PAGES), "Unreviewed report")
    items = {}
    for path in sorted(failed):
        file, digest = resolve(path, roots(base) + [base / DOCUMENTS])
        require(digest == targets[path]["digest"], "Original report changed")
        result = inspect(path, targets[path], native["records"][path], layout["records"][path], file)
        items[path] = dict(result, months=counts[path])
    return dict(items=items, layout=LAYOUT, native=REGISTER, affected=[list(x) for x in sorted(expected)],
                holdout_locked=True, strategy_input_approved=False, outcomes_examined=False)


def summary(packet):
    items = packet["items"].values()
    return dict(proof=pin(packet), papers=len(items), uses=sum(v["months"] for v in items),
                unique=len(packet["affected"]), positions=sum(len(v["checks"]) for v in items),
                by_reason=Counter(v["reason"] for v in items), holdout_locked=True, outcomes_examined=False,
                strategy_input_approved=False, input_changes=0)


def report(base, *, save=False):
    raw = assemble(base)
    result = summary(raw)
    require(result["proof"] == PROOF, "Unexpected manual follow-up")
    if save:
        persist(base / DOCUMENTS / "native-exceptions", raw)
    return result


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
