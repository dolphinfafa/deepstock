"""Verify bounded issuer communications at the three earlier revenue intersections. No network or results."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import date, datetime
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re

from deepstock.strategies.us.sec_events import sessions
from scripts.report_sec_outlook_notices import PRIOR, SAFETY, inspect, pin, preserve, require
from scripts.report_sec_prior_outlook import normalized

CALENDAR = "50d66641d8797e57283b1fb7f48e583989e4bd1552049938973aebecb8e99bf2"
# Manual issuer-page review. Notices carry event dates. News items retain their publication dates.
REVIEW = (
    (65, "2024-03-06", "notice",
     "https://www.intc.com/news-events/press-releases/detail/1676/intel-corporation-to-participate-in-upcoming-investor"),
    (65, "2024-04-02", "presentation",
     "https://www.intc.com/news-events/press-releases/detail/1681/intel-corporation-to-host-investor-webinar-on-new-segment"),
    (129, "2024-05-29", "announcement",
     "https://investors.arista.com/Communications/Press-Releases-and-Events/Press-Release-Detail/2024/Arista-Delivers-Holistic-AI-Solutions-in-Collaboration-with-NVIDIA/default.aspx"),
    (129, "2024-06-04", "notice",
     "https://investors.arista.com/Events/Events/Event-Details/2024/William-Blair-44th-Annual-Growth-Stock-Conference-2024-EsVPa75tAO/"),
    (129, "2024-06-05", "notice",
     "https://investors.arista.com/Events/Events/Event-Details/2024/Aristas-10-year-IPO-Celebration-Webcast-2024-xaaBdHC1p8/"),
    (129, "2024-06-05", "announcement",
     "https://investors.arista.com/Communications/Press-Releases-and-Events/Press-Release-Detail/2024/Arista-Unveils-Etherlink-AI-Networking-Platforms/default.aspx"),
    (129, "2024-06-07", "notice",
     "https://investors.arista.com/Events/Events/Event-Details/2024/2022-Annual-Meeting-of-Stockholders/default.aspx"),
    (129, "2024-07-02", "schedule",
     "https://investors.arista.com/Communications/Press-Releases-and-Events/Press-Release-Detail/2024/Arista-Networks-to-Announce-Q2-2024-Financial-Results-on-Tuesday-July-30th-2024/default.aspx"),
    (186, "2024-09-18", "presentation",
     "https://ir.crowdstrike.com/events/event-details/investor-briefing-falcon-1"),
)
MATERIALS = {
    65: ("https://d1io3yog0oux5.cloudfront.net/_a84879c1f29e30dc2eb3f84c153c7601/intel/db/861/9015/pdf/Intel_New_Segment_Reporting_Webinar_-_for_posting_to_INTC.com.pdf",
         35, "f45013bcf070026e034395bfae060157622d40a3abbd8f70efb5208f9791dc6a",
         "b93a14fdb79152b0d061a8e2b1ea241d400c092a2b8f7f055e86d302a775adc7"),
    186: ("https://ir.crowdstrike.com/static-files/5e90e9f1-4c37-4db0-88b5-ae21dfda9914",
          89, "17c01c05acacc1dc73618bfaeb7716f1ab450d3da16e462c47381059b9d1a020",
          "5eb37095060a6fcde795068e59a73c90901f3c85f12d27c5321accc1bfd8aebf"),
}
DATES = {65: (50863, "2024-03-30"), 129: (1596532, "2024-06-30"), 186: (1535527, "2024-10-31")}
REFERENCE = "estimatesandrevenueguidancewereprovidedonaugust28,2024"
ANCHORS = {
    65: {1: ("newsegmentreportingwebinar", "april2,2024"),
         32: ("2030target", "intelconsolidated", "non-gaap"),
         33: ("break-evenfoundry", "epsaccretion", "by2030")},
    186: {1: ("crowdstrikeinvestorbriefing", "september2024"),
          73: ("2hfy25", "subscriptionrevenue", REFERENCE),
          74: ("2hfy25", "arrheadwinds", REFERENCE),
          75: ("2hfy25", "totalrevenueheadwinds", "guidancerevision", "issuedaugust28,2024", REFERENCE),
          82: ("targetmodelbyfullyearfy29", "non-gaap")},
}
KEYWORDS = re.compile(r"guidance|outlook|reaffirm|withdra|revis|supersed|reiterat|confirm|"
                      r"q[13](?:fy)?(?:20)?2[45]|(?:first|third)quarter|"
                      r"\$12\.2|\$13\.2|\$979\.2|\$984\.7|\$0\.8[01]|\$0\.13|\$\(?0\.25|eps")


def qualify(item, stamp):
    """Both event clocks are binding. Use only interior New York calendar days."""
    i = item["i"]
    prior, last = item["prior"], item["event"]
    t0, t1, t2 = (datetime.fromisoformat(t) for t in (prior["accepted"], last["accepted"], item["minute"]))
    require(all(t.utcoffset() is not None for t in (t0, t1, t2)) and
            prior["cik"] == last["cik"] == item["cik"] and item["tags"]["revenue"] and
            DATES[i] == (item["cik"], item["period"]), "Changed revenue intersection")
    start = max(date.fromisoformat(prior["filed"]), t0.astimezone(sessions.NEW_YORK).date())
    end = min(date.fromisoformat(last["filed"]), *(t.astimezone(sessions.NEW_YORK).date() for t in (t1, t2)))
    require(start < date.fromisoformat(stamp) < end, "Communication outside the open interval")
    return [start.isoformat(), end.isoformat()]


def receipt(i, body, metadata, event):
    url, _, digest, record = MATERIALS[i]
    require(sha256(body).hexdigest() == digest and sha256(metadata).hexdigest() == record, "Changed public bytes")
    info = json.loads(metadata)
    when = datetime.fromisoformat(info["obtained"])
    require(info["url"] == url and info["status"] == 200 and info["source"] == "current_public_version"
            and info["digest"] == digest and info["size"] == len(body) and body.startswith(b"%PDF-")
            and when > datetime.fromisoformat(event["minute"]) and
            when > datetime.fromisoformat(event["event"]["accepted"]), "Missing late delivery evidence")
    return dict(digest=digest, receipt=record, late=True, http_modified=info["last_modified"])


def marks(i, pages):
    require(len(pages) == MATERIALS[i][1], "Unexpected presentation length")
    indexed = [normalized(v) for v in pages]
    for number, tokens in ANCHORS[i].items():
        require(all(t in indexed[number - 1] for t in tokens), "Changed page or horizon")
    return dict(text=pin(indexed), blank=[p for p, v in enumerate(indexed, 1) if not v],
                candidates=[p for p, v in enumerate(indexed, 1) if KEYWORDS.search(v)],
                anchors=list(ANCHORS[i]))


def readings(root, i, event):
    import pypdf
    import pypdfium2 as pdfium
    require(str(pdfium.PYPDFIUM_INFO) == "5.16.1" and pypdf.__version__ == "7.4.2", "Unexpected PDF reader")
    body = (root / f"{i}.pdf").read_bytes()
    source = receipt(i, body, (root / f"{i}.json").read_bytes(), event)
    secondary = pypdf.PdfReader(BytesIO(body))
    source["pypdf"] = marks(i, [p.extract_text() for p in secondary.pages])
    pages = []
    with pdfium.PdfDocument(body) as doc:
        for page in doc:
            text = page.get_textpage()
            try:
                pages.append(text.get_text_bounded())
            finally:
                text.close()
                page.close()
    source["pdfium"] = marks(i, pages)
    return source


def report(root, save=False):
    calendar = inspect()
    require(pin(calendar) == CALENDAR and calendar["prior"] == PRIOR, "Different prior communication window")
    events = {r["i"]: r for r in calendar["records"] if r["tags"]["revenue"]}
    require(len(calendar["records"]) == 8 and events.keys() == DATES.keys(), "Missing prior range")
    records = []
    for i, day, kind, url in REVIEW:
        limits = qualify(events[i], day)
        item = dict(i=i, date=day, kind=kind, link=url, boundaries=limits, speech_unknown=True)
        if kind == "presentation":
            item["pages"] = readings(root, i, events[i])
        records.append(item)
    require(len({r["link"] for r in records}) == len(records) and
            [r["i"] for r in records if "pages" in r] == list(MATERIALS), "Incomplete manual review")
    data = dict(calendar=CALENDAR, references=pin(REVIEW), records=records, retrospective_only=True,
                current_results_compared=False, independent_consensus=False, exact_delivery=False,
                revisions_inferred=False, **SAFETY)
    return dict(proof=preserve(root, "verified", data, save=save), references=pin(REVIEW),
                sources=Counter(r["kind"] for r in records),
                pages={str(r["i"]): r["pages"] for r in records if "pages" in r}, **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path, required=True)
    cli.add_argument("--save", action="store_true")
    args = cli.parse_args()
    print(json.dumps(report(args.root, args.save), sort_keys=True))
