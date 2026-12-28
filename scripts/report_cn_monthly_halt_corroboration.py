"""Compare retained exchange notices with C1 multi-period and incomplete interruption records."""
from __future__ import annotations

import argparse
from collections import Counter
import csv
import gzip
import json
from pathlib import Path

from scripts.cn_monthly_minute_notices import PROOF as NOTICES, ROOT as ARCHIVE, combine, content, extract
from scripts.report_cn_halt_memos import (
    ABSENT, FOCUS, FOCUS_SHA, HALTS, MEMO, PAGES, PAST, PAST_SHA, RESULT, classify, page, pinned, report as memos,
)
from scripts.report_cn_monthly_halt_register import DEFAULT, pinned_sessions
from scripts.report_cn_monthly_halt_validation import (
    BASE, EVIDENCE, ISSUE, PROOF as VALIDATED, ROOT, SAFETY, TIMING, WIDTHS, keyed, load, persist, pin, require,
)
from scripts.report_cn_monthly_multiple_halts import UNFINISHED
from scripts.report_cn_status_evidence import memo_match, text_sha256


PROOF = "b5ca97aecaf2ae9555dac6364e274b1fc5fd56bd2236873222d76f163295e372"
ENDS = {
    ("000078.SZ", "20150320"): ("20150331", "https://epaper.stcn.com/paper/zqsb/page/1/2015-03/31/B006/20150331B006_pdf.pdf#page=1"),
    ("000979.SZ", "20180828"): ("20180829", "https://pdf.dfcfw.com/pdf/H2_AN201808281184081482_1.pdf#page=3"),
}
NEWS = "https://www.cs.com.cn/ssgs/gsxw/201808/t20180829_5865199.html"


def selected(r):
    return r["group"] in ("multiple", "open_end", "blank_pair") or bool(r["difference"])


def previous_tables(base):
    require(memos(base)["receipts"] == PAGES, "Different earlier page coverage")
    links = {}
    for group, path, version in (("past", PAST, PAST_SHA), ("focus", FOCUS, FOCUS_SHA)):
        require(text_sha256(path) == version, "Different registered memo source")
        for r in csv.DictReader(path.read_text(encoding="ascii").splitlines()):
            key = (r["symbol"], r["session"], group)
            require(key not in links, "Repeated notice date")
            links[key] = r
    return links


def retained(base, symbol, day, residual, links):
    refs, evidence, lines = [], [], []
    older = base / EVIDENCE.name
    for source in (older / "past", older / "focus", base / HALTS):
        folder = source / "memo" / symbol[:6]
        for file in sorted(folder.glob("*.gz"), key=lambda p: int(p.stem)):
            n = int(file.stem)
            version, labels = page(folder, symbol, n, [day])
            if not labels[day]:
                continue
            if source.name == HALTS:
                if (symbol, day) in ABSENT:
                    require(not any("\u505c\u724c" in h for h in labels[day]), "Unexpected new halt headline")
                else:
                    require((n, version) in residual.get((symbol, day), ()), "Different earlier memo receipt")
            elif (n, version) not in residual.get((symbol, day), ()):
                matching = [v for (s, _, group), v in links.items() if s == symbol and group == source.name and
                            v["memo_sha256"] == version and v["memo_source"] == MEMO+symbol[:6]+f"/bw_{n}.shtml"]
                require(matching, "Unregistered earlier memo page")
                for record in matching:
                    memo_match(record, older, source.name)
            raw = gzip.decompress(file.read_bytes())
            bounds, _, items = content(raw, symbol, day)
            require(bounds[0] <= day <= bounds[1], "Wrong dated row")
            idx = len(refs)
            refs.append(dict(source=source.name, number=n, receipt=version, date_bounds=list(bounds),
                             address=MEMO+symbol[:6]+f"/bw_{n}.shtml", rows=pin(items)))
            for j, (heading, body) in enumerate(items):
                if "\u505c\u724c" in heading:
                    lines.append(heading)
                notice = extract(symbol, day, heading, body)
                if notice:
                    evidence.append(dict(ref=idx, row=j, **notice))
    return dict(pages=refs, headings=classify(lines, day) if lines else None, **combine(evidence))


def rounded(periods):
    result = []
    for v in periods:
        a, b = v["start"], v["end"]
        require(34200 <= a < b <= 54000 and (v["start_seconds"] or a % 60 == 0) and
                (v["end_seconds"] or b % 60 == 0), "Unverified notice precision")
        result.append([a-a % 60, b-b % 60])
    return result


def compare(r, source):
    periods = source["periods"]
    minute = rounded(periods)
    raw, calendar = r["raw"], r["calendar"]
    if source["conflict"]:
        state = "overlap"
    elif not minute:
        state = "untimed"
    elif not raw:
        state = "outside_input"
    elif minute == raw:
        state = "printed_minutes"
    elif minute == calendar:
        state = "calendar_only"
    else:
        state = "other"
    if (r["symbol"], r["day"]) == ISSUE:
        supplement = r["supplemental"]
        require(state == "calendar_only" and supplement and supplement["exact_starts"] ==
                [[v["start"], v["end"]] for v in periods] and
                all(v["start_seconds"] and not v["end_seconds"] for v in periods), "Third start not corroborated")
    signed = bool(periods) and all(t["signed"] > 0 for t in periods)
    require(signed == source["signed"], "Incomplete exchange attribution")
    return dict(status=state, periods=periods, signed=signed, signed_intervals=sum(t["signed"] > 0 for t in periods),
                nonzero_starts=sum(t["start"] % 60 != 0 for t in periods),
                precise_starts=sum(bool(t["start_seconds"]) for t in periods), missing_time=source["date_only"])


def resolution(key, prior, r, days, read):
    """Keep later issuer dates retrospective. Do not assign a same-day end."""
    end, url = ENDS[key]
    s, d = key
    require(prior["recorded"] == UNFINISHED[key] and not r["raw"] and r["group"] == "open_end" and
            d in days and end in days and end > d, "Wrong interruption or return")
    period = days[days.index(d):days.index(end)+1]
    span = []
    for stamp in period:
        rows = [v for v in read(stamp, "suspend_d") if v["ts_code"] == s]
        require(all(v["trade_date"] == stamp for v in rows), "Wrong trading date")
        span.append([[v["suspend_type"], v["suspend_timing"]] for v in rows])
    require(span[0] == [["S", prior["recorded"]]], "Different open-ended string")
    if s == "000078.SZ":
        require(len(span) == 8 and span[1:-1] == [[["S", None]]]*6 and span[-1] == [["R", None]] and
                r["calendar"] == [[37740, 54000]], "Different intervening dates or earlier minute")
    else:
        require(len(span) == 2 and span[-1] == [] and r["agreement"] == "no_identity",
                "Unexpected next session or calendar identity")
    return dict(return_day=end, publication=url, contemporary=NEWS if s == "000979.SZ" else None,
                sessions=period, markers=span, assigned_end=None, historical_delivery_verified=False)


def inspect(base, timings=None, verification=None):
    if timings is None:
        timings = load(base / ROOT / "intervals", TIMING)
    if verification is None:
        verification = load(base / ROOT / "validation", VALIDATED)
    require(pin(timings) == TIMING and pin(verification) == VALIDATED, "Unrecognized interruption review")
    links = previous_tables(base)
    rows = keyed(timings["records"])
    notices = keyed(load(base / ARCHIVE.name / "checks", NOTICES)["records"])
    old = pinned(base / HALTS / ("residual-"+RESULT+".json"), RESULT)
    residual = {(s, d): {(n, version) for n, version, _ in links} for s, d, links in old}
    _, days, _, read = pinned_sessions(base / DEFAULT.name)
    results = []
    for r in verification["records"]:
        if not selected(r):
            continue
        s, d = k = r["symbol"], r["day"]
        prior = rows[k]
        require(pin(prior) == r["source"] and prior["group"] == r["group"], "Different daily or calendar input")
        body = retained(base, s, d, residual, links)
        earlier = notices.get(k)
        require(not (body["pages"] and earlier), "Overlapping retained sources need reconciliation")
        source = earlier or body
        checked = compare(r, source)
        later = resolution(k, prior, r, days, read) if k in ENDS else None
        results.append(dict(symbol=s, day=d, kind=r["group"], slot=r["slot"], agreement=r["agreement"],
                            origin="prior" if earlier else "archive" if body["pages"] else "none",
                            input=pin(r), receipt=pin(source), copies=len(source["pages"]), headings=body["headings"],
                            checked=checked, references=body["pages"], subsequent=later, opening_verified=False))
    require(len(keyed(results)) == 121 and {k for k, v in keyed(results).items() if v["subsequent"]} == ENDS.keys(),
            "Incomplete complex cases")
    return dict(host="server", inputs=[TIMING, VALIDATED, NOTICES, PAST_SHA, FOCUS_SHA, RESULT, PAGES],
                records=results, **SAFETY)


def profile(rows):
    checked = [v["checked"] for v in rows]
    return dict(dates=len(rows), origins=Counter(v["origin"] for v in rows),
                status=Counter(v["status"] for v in checked), signed=sum(v["signed"] for v in checked),
                periods=sum(len(v["periods"]) for v in checked), copies=sum(v["copies"] for v in rows),
                starts=sum(v["precise_starts"] for v in checked), nonzero=sum(v["nonzero_starts"] for v in checked),
                signed_periods=sum(v["signed_intervals"] for v in checked),
                headings=Counter(v["headings"]["label"] for v in rows if v["headings"]))


def counts(rows):
    groups = {label: profile([v for v in rows if v["kind"] == label])
              for label in ("multiple", "single", "open_end", "blank_pair")}
    multi = [v for v in rows if v["kind"] == "multiple"]
    return dict(groups, missing=profile([v for v in multi if v["agreement"] == "no_identity"]),
                monthly=profile([v for v in multi if v["slot"] in WIDTHS]))


def report(base=BASE, *, save=False):
    doc = inspect(base)
    require(pin(doc) == PROOF, "Different notice evidence")
    if save:
        persist(base / ROOT / "corroboration", doc)
    return dict(proof=PROOF, counts=counts(doc["records"]), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=BASE)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
