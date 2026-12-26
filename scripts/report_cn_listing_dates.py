"""Date the public start evidence for all observed C1 listing gaps. No panel or decision output."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path

from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.cn_listing_directory import FOLDER, intervals, schedule
from scripts.cn_prior_sample import open_register
from scripts.report_cn_correction_evidence import pin
from scripts.report_cn_listing_clauses import (
    ALTERNATE, CONFLICT, LOG, PAGES, TABLE_SHA, choices, related, review,
)
from scripts.report_cn_listing_gaps import pinned_sessions, report as reconcile
from scripts.report_cn_listing_inventory import catalogue
from scripts.report_cn_listing_readings import archive
from scripts.report_cn_opening_checks import calendar_slots
from scripts.report_cn_statement_evidence import require

SERVER = "d36537ec46b4e9b66fabbe69b8b64ad7fd217d4394ea3da07f4103549f601cc3"
CHECKS = "4d7b305459aad8c81870ba00b4705ce129e9b88d337ffcb99e32fc604fcda8a0"
REFERENCE = "908d30a948387ab48419c1938769c385e698c0d2221efcd3afaafbfad11d0e34"
SUMMARY = "cf73e4ef5a118505e7eec924f40cfca0ada91a5a1691d976d085c18c1f613047"
SLOTS = ("month_end", "first_session", "sessions_2_to_5", "other")

# Dated issuer disclosures inspected separately in the public archive. These are
# sensitivity checks only, beyond the fixed 35-day and warm-up directory windows.
NOTES = {
    "000156.SZ": ["20060413", "20080430", "https://disc.static.szse.cn/disc/disk01/finalpage/2008-04-30/"
                  "4cb138ed-7a70-4268-8161-0d9a96f10e33.PDF#page=1", "1-2"],
    "000403.SZ": ["20070427", "20090504", "https://static.cninfo.com.cn/finalpage/2009-05-04/52034098.PDF#page=1", "1"],
    "000732.SZ": ["20070511", "20080425", "https://static.cninfo.com.cn/finalpage/2008-04-25/39118780.PDF#page=1", "1"],
}


def verified(base, cache):
    root = base / FOLDER
    catalog, (retained, originals, fresh, _) = catalogue(base)
    frames = open_register(root / "readings", PAGES)
    prior = open_register(root / "readings", SERVER)
    checked = open_register(root / "clauses", CHECKS)
    selected, keys = choices(), intervals()
    extra = related(keys)
    require(checked["ledger"] == frames["receipts"] == LOG and checked["observations"] == PAGES
            and checked["table"] == TABLE_SHA and checked["other_dates"] == ALTERNATE
            and checked["records"].keys() == selected.keys() and checked["controls"].keys() == extra.keys()
            and frames["input"] == pin(fresh) and frames["records"].keys() == fresh.keys()
            and prior["input"] == pin(retained) and prior["records"].keys() == retained.keys()
            and prior["receipts"] == pin(originals), "Changed receipts, dates or labels")
    _, server, ledger = archive(base, "server")
    require(ledger == prior["receipts"], "Unexpected retained versions")
    windows = schedule(keys)
    for path, (file, digest) in server.items():
        code, day, _ = retained[path]
        other, _ = review(file, digest, code, day, prior["records"][path], cache, keys, windows, None)
        require(not other, "Different date in retained notices")
    for path, row in {**selected, **extra}.items():
        i, event, pub = row["index"], row["event"], row["publication"]
        window = row.get("window", str(i) + ("/warm" if event == "start" else "/stop"))
        entry = catalog[window][path]
        record = frames["records"][path]
        loc = record["mentions"][str(i) + "/" + event]
        proof = checked["records" if path in selected else "controls"][path]
        require(entry[:2] == ["notice", "pdf"] and entry[3] == record["code"] == row["symbol"][:6]
                and entry[4] == record["day"] == loc["day"] == pub and record["proof"]["complete"]
                and loc["effective"] == row["effective"] and proof["page"] == int(row["page"])
                and proof["page"] in loc["common"]["near"] and proof["code"] == loc["common"]["code"]
                and proof["code"] and proof["wording"] and proof["digest"] == record["proof"]["digest"]
                and proof["texts"] == record["proof"]["texts"], "Publication or common page not verified")
        if path in selected:
            require("\u53d6\u6d88" not in entry[-1], "Cancelled announcement cannot establish a boundary")
    require("\u53d6\u6d88" in catalog["2/stop"]["finalpage/2017-12-09/1204206641.PDF"][-1], "Changed cancellation")
    return keys, selected, extra


def later_day(publication, day):
    return "before" if publication < day else "same_day" if publication == day else "later"


def clocks(keys, selected, extra):
    """Both the audited publication and the effective day matter. Never use an ending to infer a start."""
    by_event = {(r["index"], r["event"]): r for r in selected.values()}
    known = {}
    for i, (symbol, start, end, outcome) in enumerate(keys):
        original = by_event[i, "start"]
        pub = strict = original["publication"]
        if original["source"].endswith(CONFLICT):
            corroboration, = [r for r in extra.values() if r["index"] == i and r["event"] == "start"]
            strict = corroboration["publication"]
            require(strict > pub and corroboration["effective"] == start, "Missing corroborating source")
        require((symbol in NOTES) == (strict != pub or original["clause"] == "history"),
                "Unknown source outside the fixed register")
        external = strict
        if symbol in NOTES:
            expected, external, _, _ = NOTES[symbol]
            require(expected == start and start < external < "20100101" <= strict, "Changed sensitivity date")
        stop_day = None if outcome == "coverage_limit" else by_event[i, outcome]["publication"]
        require(start == original["effective"] and pub <= strict < end
                and (stop_day is None or start < stop_day < end), "Changed dates or unconfirmed ending")
        known[i] = dict(published=pub, strict=strict, supplemented=external, stop=stop_day)
    return known


def explain(keys, known, days, slots, listings):
    """Aggregate across every session, with explicit zero counts, and no per-asset decisions or state."""
    counts = defaultdict(Counter)
    gaps, audit, starts, endings = [], [], Counter(), Counter()
    profile = {}
    for i, (code, start, end, outcome) in enumerate(keys):
        stamps = known[i]
        positions = [j for j, d in enumerate(days) if start <= d < end]
        require(positions and days[positions[0]] >= listings[code] and (start < days[0] or days[positions[0]] == start)
                and (end in days) == (outcome != "coverage_limit"), "Unexpected first or last session")
        observed = Counter(slots.get(j, "other") for j in positions)
        audit.append([i, code, start, end, outcome, len(positions), *[observed[name] for name in SLOTS[:3]],
                      days[positions[0]], days[positions[-1]], end in days, listings[code]])
        starts[later_day(stamps["published"], start)] += 1
        if stamps["stop"]:
            endings[outcome + "/" + later_day(stamps["stop"], end)] += 1
        for j in positions:
            d = days[j]
            label = slots.get(j, "other")
            timing = "prior" if stamps["strict"] < d else "same_day" if stamps["strict"] == d else "unpublished"
            counts[j][timing] += 1
            if timing != "prior":
                gaps.append([d, code, label, timing, stamps["supplemented"] < d])
    for j, day in enumerate(days):
        profile[day] = [slots.get(j, "other"), *[counts[j][k] for k in ("prior", "same_day", "unpublished")]]
    distribution = {}
    for key in (*SLOTS, "all"):
        batch = [v[1:] for v in profile.values() if key == "all" or v[0] == key]
        improved = sum(g[-1] for g in gaps if key == "all" or g[2] == key)
        before, same, later = [sum(v[i] for v in batch) for i in range(3)]
        distribution[key] = dict(sessions=len(batch), unaffected=sum(not sum(v[1:]) for v in batch),
                                 no_absence=sum(not sum(v) for v in batch), total=before + same + later,
                                 prior=before, same_day=same, unpublished=later, with_notes=before + improved)
    return dict(intervals=audit, calendar=profile, gaps=sorted(gaps), starts=dict(starts), ends=dict(endings),
                timing=distribution)


def report(base, cache, save=False):
    source = base / DEFAULT.name
    original = reconcile(source)
    require(pin(original) == REFERENCE and original["matched_absences"] == 28915, "Changed daily reconciliation")
    _, days, names, _ = pinned_sessions(source)
    keys, selected, extra = verified(base, cache)
    known = clocks(keys, selected, extra)
    detail = explain(keys, known, days, calendar_slots(days), {r["ts_code"]: r["list_date"] for r in names})
    require(pin(detail["intervals"]) == SUMMARY and detail["timing"]["all"]["total"] == 28915
            and len(detail["calendar"]) == original["sessions"] == 2674, "Different calendar or missing records")
    packet = dict(scope=REFERENCE, receipts=CHECKS, related=SERVER, table=TABLE_SHA, public_notes=NOTES,
                  dates=[known[i] for i in range(len(keys))], coverage=detail, holdout_locked=True,
                  returns_examined=False, strategy_input_approved=False)
    if save:
        persist(base / FOLDER / "review", packet)
    return dict(proof=pin(packet), starts=detail["starts"], ends=detail["ends"], timing=detail["timing"],
                gaps=detail["gaps"], sessions=pin(detail["calendar"]), public_notes=pin(NOTES),
                holdout_locked=True, returns_examined=False, strategy_input_approved=False)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--cache", type=Path, required=True)
    cli.add_argument("--save", action="store_true")
    args = cli.parse_args()
    print(json.dumps(report(args.base, args.cache, args.save), sort_keys=True))
