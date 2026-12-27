"""Dated amendment metadata on all 200 results events, without crediting a later version to a release."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import date, datetime, timedelta
import json

from deepstock.data.store import digest
from deepstock.strategies.us.sec_events import history, sessions
from scripts.capture_sec_periodic_pairs import (
    FORMS, OUTPUT, SELECTION, SOURCE, documents, frozen, pin,
)
from scripts.capture_sec_spacing_supplement import preserve
from scripts.report_sec_prior_metadata import (
    ARCHIVE_CHECKS, EARLIER, EVENTS, LAG, LOCKS, eligible, locked, require, search, select,
)
from scripts.report_sec_spacing_earlier import EARLY


COPIES = "f4755a8711fd2ec485f155164ecfce60cb831f0382f977cebefe13885c04d54a"
HISTORY = "c1604dc29be5a62b1e71cfded420e42046736ca75c18c2f9a3597e446a82c296"
FIRST_DAY, LAST_DAY = "2022-01-01", "2024-12-31"
OMIT = "0000916365-23-000037"
FORMS_USED = {f + suffix for f in FORMS | {"8-K"} for suffix in ("", "/A")}


def metadata(issuers):
    hashes, rows = {}, {}
    for issuer in sorted(issuers):
        path = SOURCE / "submissions" / f"{issuer}.json"
        raw = json.loads(path.read_bytes())
        require(int(raw["cik"]) == issuer, "Changed issuer metadata")
        hashes[str(issuer)] = digest(path)
        rows[str(issuer)] = [r for r in raw["rows"] if FIRST_DAY <= r["filing_date"] <= LAST_DAY
                             and r["form"] in FORMS_USED]
    require(len(issuers) == 174 and pin(hashes) == COPIES and pin(rows) == HISTORY, "Different submissions history")
    return rows


def event_window(when, filed, event, cutoff):
    """Classify timestamps separately from whether the amendment meets the prior-only rule."""
    require(when.utcoffset() == cutoff.utcoffset() == event.utcoffset() == timedelta(0)
            and LAST_DAY >= filed.isoformat() >= FIRST_DAY and event < cutoff, "Wrong decision clock")
    if eligible(when, filed, event):
        return "prior_eligible"
    if when < event:
        return "prior_too_late"
    if when == event:
        return "simultaneous"
    if when < cutoff:
        return "after_before_cutoff"
    return "at_or_after_cutoff"


def excluded(record, event_accessions, mode):
    """Isolate one independently verified backdated personnel notice. No replacement clock."""
    if record["accession"] != OMIT:
        return False
    require(OMIT not in event_accessions and int(record["cik"]) == 916365 and record["form"] == "8-K"
            and record["filing_date"] == record["report_date"] == "2023-02-09"
            and record["items_raw"] == "5.02,9.01"
            and history.bulk_acceptance_to_utc(record["acceptance_bulk"], mode).isoformat()
            == "2023-02-17T12:22:18+00:00", "Unexpected filing clock exception")
    return True


def timed(row, issuer, mode):
    key = row["accession"]
    when = history.bulk_acceptance_to_utc(row["acceptance_bulk"], mode)
    filed = date.fromisoformat(row["filing_date"])
    report = date.fromisoformat(row["report_date"])
    local = when.astimezone(sessions.NEW_YORK).date()
    require(history.ACCESSION.fullmatch(key) and int(row["cik"]) == issuer and row["form"] in FORMS_USED
            and FIRST_DAY <= filed.isoformat() <= LAST_DAY and local <= filed, "Unexpected accession or clock")
    if row["form"].removesuffix("/A") in FORMS:
        require(report < local, "Periodic report predates fiscal end")
    items = sorted({v.strip() for v in row["items_raw"].split(",") if v.strip()})
    return dict(form=row["form"], cik=issuer, accession=key, period=report.isoformat(), filed=filed.isoformat(),
                accepted=when.isoformat(), items=items, source=pin(row))


def stamp(row, event, cutoff):
    when, filed = datetime.fromisoformat(row["accepted"]), date.fromisoformat(row["filed"])
    return dict(record=row, timing=event_window(when, filed, event, cutoff),
                day_delta=(filed - event.astimezone(sessions.NEW_YORK).date()).days,
                lag_before_cutoff=when + LAG < cutoff)


def related(records, issuer, form, end, event, cutoff):
    """An annual column cannot be a quarterly original, even with an identical end date."""
    require(form in FORMS and all(r["cik"] == issuer for r in records), "Issuer or form mismatch")
    selected = [r for r in records if r["period"] == end and r["form"].removesuffix("/A") == form]
    selected.sort(key=lambda r: (r["accepted"], r["accession"]))
    require(len(selected) == len({r["accession"] for r in selected}), "Duplicate periodic accession")
    originals = [v for v in selected if v["form"] == form]
    changes = []
    for v in selected:
        if v["form"] == form:
            continue
        prior = [r["accession"] for r in originals if r["accepted"] < v["accepted"]]
        link = "missing" if not prior else ("unique" if len(prior) == len(originals) == 1 else "ambiguous")
        changes.append(dict(**stamp(v, event, cutoff), preceding=prior, link=link))
    return dict(form=form, end=end, originals=[r["accession"] for r in originals], amendments=changes)


def notices(records, first, event, cutoff):
    """The item tags are issuer-level leads. They cannot prove a particular accounting change."""
    require(first["form"] == "8-K" and first["accepted"] == event.isoformat(), "Different release")
    result = {"non_reliance": [], "same_day_item": []}
    for row in records:
        require(row["cik"] == first["cik"], "Wrong filing issuer")
        if row["form"] not in ("8-K", "8-K/A"):
            continue
        marked = stamp(row, event, cutoff)
        if "4.02" in row["items"] and marked["day_delta"] >= -365:
            result["non_reliance"].append(marked)
        if row["form"] == "8-K/A" and "2.02" in row["items"] and row["period"] == first["period"]:
            result["same_day_item"].append(marked)
    return result


def verify_original(record, result):
    require(result["originals"] == [record["accession"]] and record["form"] == result["form"]
            and record["period"] == result["end"], "Earlier selection or period changed")


def inspect(i, entry, pair, before, extra, rows, mode):
    issuer = int(entry["cik"])
    event = datetime.fromisoformat(entry["acceptance_at"])
    cutoff = datetime.fromisoformat(entry["decision_cutoff"])
    require(i == before["i"] == pair["index"] and issuer == before["cik"]
            and entry["accession"] == before["accession"] and event == datetime.fromisoformat(before["acceptance"])
            and pair["session"] == entry["session"] and cutoff == sessions.decision_cutoff(
                date.fromisoformat(pair["session"])), "Different event, session or clock")
    stamped = [timed(r, issuer, mode) for r in rows]
    by_key = {r["accession"]: r for r in stamped}
    require(len(by_key) == len(rows), "Repeated accession for issuer")
    anchor = by_key[entry["accession"]]
    require(anchor["filed"] == entry["filing_date"] and "2.02" in anchor["items"], "Wrong Item 2.02 filing")
    cases = []

    def add(source, role, form, period, selected=None):
        result = related(stamped, issuer, form, period, event, cutoff)
        if selected is not None:
            verify_original(selected, result)
            row = by_key[selected["accession"]]
            require(all(row[key] == selected[key] for key in ("form", "period", "cik", "accepted", "filed")),
                    "Different original filing")
        cases.append(dict(source=source, role=role, **result))

    current = pair["current"]
    previous = pair["candidates"]
    require(len(previous) <= 1 and (current or not previous), "Unexpected comparator")
    if current:
        add("frozen", "current", current["form"], current["period"], current)
    if previous:
        add("frozen", "prior", previous[0]["form"], previous[0]["period"], previous[0])
    references = [(p["group"], p, p) for p in before["comparisons"]]
    if extra:
        require(extra["i"] == i and extra["cik"] == issuer and extra["accession"] == entry["accession"]
                and extra["acceptance"] == before["acceptance"], "Incorrect supplemental event")
        references.extend(("spacing", p, p["metadata"]) for p in extra["comparisons"])
    differences = []
    for source, comparison, claim in references:
        form, now, then = comparison["form"], comparison["latest"], comparison["end"]
        earlier = search(issuer, form, then, event, rows, mode)
        require(all(claim[k] == v for k, v in earlier.items()) and form in FORMS and then < now,
                "Changed earlier-only result")
        add(source, "current", form, now)
        add(source, "prior", form, then)
        for role, date_text, target in (("current", now, current), ("prior", then, previous[0] if previous else None)):
            status = ("no_reference" if not target else "other_form" if target["form"] != form
                      else "other_date" if target["period"] != date_text else "same")
            differences.append([source, role, status])
    return dict(i=i, anchor=anchor, cutoff=cutoff.isoformat(), searches=cases, agreement=differences,
                **notices(stamped, anchor, event, cutoff))


def measure():
    events = list(select(SOURCE / EVENTS))
    archive = metadata({int(e["cik"]) for e in events})
    early = locked(OUTPUT / "exhibit-earlier", EARLIER)
    extra = locked(OUTPUT / "spacing-earlier", EARLY)
    require(not early["current_periodic_inputs"] and not extra["current_periodic_inputs"], "Dependent earlier check")
    spacing = {r["i"]: r for r in extra["records"]}
    original = frozen()
    cal = SOURCE / "calibration.json"
    require(len(events) == 200 and len(spacing) == len(extra["records"]) == 13 and len(documents(original)) == 364
            and digest(cal) == ARCHIVE_CHECKS[cal.name], "Different filing history")
    mode = json.loads(cal.read_bytes())["mode"]
    keys = {r["accession"] for r in events}
    skipped = [r for rows in archive.values() for r in rows if excluded(r, keys, mode)]
    require(len(skipped) == 1, "Changed count of backdated notices")
    filtered = {c: [r for r in v if r["accession"] != OMIT] for c, v in archive.items()}
    records = [inspect(i, e, p, r, spacing.get(i), filtered[str(int(e["cik"]))], mode)
               for i, (e, p, r) in enumerate(zip(events, original, early["records"], strict=True))]
    return dict(records=records, sources=[COPIES, HISTORY, EARLIER, EARLY, SELECTION, ARCHIVE_CHECKS[cal.name]],
                excluded=pin(skipped), interval=[FIRST_DAY, LAST_DAY], outcomes_examined=False,
                **dict(LOCKS, current_periodic_inputs=True))


PROOF = "76059e807fa807ea4ba224c046a5d20d382cc72ee736dc95a6ffd56cbaf696f1"


def changes(record):
    return [v for s in record["searches"] for v in s["amendments"]]


def populations(records, terms):
    entries = [(r["i"], a) for r in records for a in terms(r)]
    return dict(events=len({i for i, _ in entries}), documents=len({a["record"]["accession"] for _, a in entries}),
                timings=Counter(a["timing"] for _, a in entries), indices=sorted({i for i, _ in entries}))


def horizon(records, days):
    """Use calendar filing days relative to event acceptance in New York. Right-censor late events."""
    start = lambda v: datetime.fromisoformat(v["accepted"]).astimezone(sessions.NEW_YORK).date()
    subset = [r for r in records if start(r["anchor"]) + timedelta(days=days) <= date.fromisoformat(LAST_DAY)]

    def after(r, f):
        return [a for a in f(r) if a["record"]["accepted"] > r["anchor"]["accepted"]
                and 0 <= a["day_delta"] <= days]

    summary = {}
    for label, group in (("all", subset), ("current", [r for r in subset if any(
            s["source"] == "frozen" and s["role"] == "current" for s in r["searches"])])):
        summary[label] = dict(events=len(group),
                              amendments=populations(group, lambda r: after(r, changes)),
                              non_reliance=populations(group, lambda r: after(r, lambda v: v["non_reliance"])),
                              same_day_item=populations(group, lambda r: after(r, lambda v: v["same_day_item"])))
    return summary


def summarize(records):
    terms = [s for r in records for s in r["searches"]]
    return dict(events=len(records), current=sum(s["source"] == "frozen" and s["role"] == "current" for s in terms),
                prior=sum(s["source"] == "frozen" and s["role"] == "prior" for s in terms),
                status=Counter("/".join([s["source"], s["role"], str(len(s["originals"]))]) for s in terms),
                agreement=Counter("/".join(x) for r in records for x in r["agreement"]),
                links=Counter(s["source"] + "/" + s["role"] + "/" + a["link"]
                              for s in terms for a in s["amendments"]),
                changes=populations(records, changes),
                non_reliance=populations(records, lambda r: r["non_reliance"]),
                same_day_item=populations(records, lambda r: r["same_day_item"]),
                windows={str(n): horizon(records, n) for n in (30, 90)})


def report(*, save=False):
    data = measure()
    require(pin(data) == PROOF, "Changed amendment dates or metadata")
    return dict(proof=preserve(OUTPUT, "amendment-calendar", data, save=save),
                **summarize(data["records"]), outcomes_examined=False, **dict(LOCKS, current_periodic_inputs=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(parser.parse_args())), sort_keys=True))
