"""Audit the scope of intervening SEC text, separately from any company forecast or market return."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime
import json
import re
import unicodedata

from deepstock.data.store import DataStore
from deepstock.strategies.us.sec_events import rules
from scripts import capture_sec_outlook_periodics as periodic
from scripts import capture_sec_outlook_notices as current
from scripts.capture_sec_notice_exhibits import AREA, ORIGINAL, PLAN, SAFETY, copies, locked, pin, preserve, require
from scripts.capture_sec_periodic_pairs import verified


EXHIBITS = "4499898e295e6d91c5a12e6d9010b10d04e2f6391a3599ddbca1e7d159852736"
EARLIER = "80281fab45540a96ec1590028438ebccaa415e67b3476ae443cdffa78eedf162"
PRIOR_REFERENCE = "financial guidance for Q1 2024"
# Manual context inventory, in the original chronological case order. No keyword is a forecast.
PRIMARY = (
    (65, "severance", "cash severance policy"),
    (65, "debt", "senior notes"),
    (65, "director", "appointed"),
    (65, "segment_presentation", "segment reporting"),
    (120, "voting", "vote of security holders"),
    (120, "debt", "underwriting agreement"),
    (121, "voting", "annual meeting"),
    (121, "business_combination", "project management"),
    (121, "director", "appointed"),
    (124, "separation_amendment", "separation agreement"),
    (124, "finance_officer", "chief financial officer"),
    (124, "director", "director"),
    (129, "operations_transition", "advisory capacity"),
    (129, "voting", "annual meeting"),
    (188, "bylaws", "restated bylaws"),
    (188, "finance_officer", "chief financial officer"),
    (188, "quarter_tax", "one-time income tax charge"),
)
OTHER = {
    2: ("director", "board of directors"),
    3: ("prior_guide_reference", PRIOR_REFERENCE),
    7: ("long_term_core_eps", "by the end of 2027"),
    8: ("director", "board of directors"),
    10: ("finance_officer", "chief financial officer"),
}
REPORTS = {
    65: ("prior_guide_reference", PRIOR_REFERENCE),
    129: ("forecast_risk", "previously issued financial guidance"),
    186: ("customer_commitments", "customer commitment packages"),
    188: ("prior_period", "June 29, 2024"),
}
CONTEXTS = {
    "quarter_tax": ("september 28, 2024", "income tax charge", "effective tax rate"),
    "long_term_core_eps": ("incremental run-rate core EPS", "2027", "non-GAAP"),
    "prior_guide_reference": ("Q1 2024", "January 25, 2024", "contemplated"),
    "customer_commitments": ("Channel File 291 Incident", "subscription", "upsell"),
}
SCAN = {
    "guidance": r"\b(?:guidance|outlook|forecasts?|reaffirm\w*|withdraw\w*|reiterat\w*)\b",
    "specific": r"\b(?:financial guidance|revenue guidance|guidance for|earnings guidance|eps guidance)\b",
    "metrics": r"\b(?:eps|earnings per share|revenue|revenues|sales)\b",
    "forward": r"\b(?:expect\w*|anticipate\w*|project\w*|forecast\w*|estimat\w*)\b",
    "event": r"\b(?:customer commitment packages|one-time income tax charge|incremental run-rate core eps)\b",
}


def normalize(html):
    text = " ".join(rules.html_to_text(html).split())
    require(text, "Empty original filing")
    return unicodedata.normalize("NFKC", text).casefold()


def annotate(case, role, landmark, text, source, received):
    """Bind manually reviewed topics to their exact text and dates. Silence never confirms a guide."""
    request = source["request"]
    require(case == request["i"] and datetime.fromisoformat(received) > datetime.fromisoformat(request["accepted"]),
            "Different issuer or wrong receipt time")
    terms = list(dict.fromkeys([landmark.casefold(), *(v.casefold() for v in CONTEXTS.get(role, ()))]))
    anchors = [text.find(t) for t in terms]
    require(min(anchors) >= 0, f"Unavailable context for {role} in {request['accession']}")
    locations = {k: [m.start() for m in re.finditer(v, text)] for k, v in SCAN.items()}
    return dict(i=case, accession=request["accession"], source=pin(source), role=role, received=received,
                words=pin(text), anchors=anchors, locations=locations)


def originals():
    rows = locked(AREA / "originals", ORIGINAL)
    require(rows == current.collect(), "Changed primaries")
    old, extra = DataStore(current.ROOT), DataStore(current.FILES)
    for entry, topic in zip(rows["records"], PRIMARY, strict=True):
        store = old if entry["retained"] else extra
        html, ref = verified(store, entry["request"]["url"], entry["receipt"]["version"])
        require(entry["receipt"] == ref, "Changed primary")
        yield annotate(*topic, normalize(html), entry, ref["observed_at"])


def attachments():
    entries = copies()
    require(locked(AREA / "attachments", EXHIBITS) == dict(source=ORIGINAL, plan=PLAN,
            records=[v for _, v in entries], **SAFETY), "Unverified exhibit")
    for idx, (body, source) in zip(OTHER, entries, strict=True):
        require(idx == source["request"]["index"], "Changed attachment order")
        yield annotate(PRIMARY[idx][0], *OTHER[idx], normalize(body), source, source["observed"])


def periodics():
    rows = locked(AREA / "earlier-periodics", EARLIER)
    require(rows == periodic.collect() and not rows["current_periodic_inputs"], "Unverified periodic source")
    store = DataStore(periodic.FILES)
    for case, entry in zip(REPORTS, rows["records"], strict=True):
        request = dict(entry["request"], i=entry["i"])
        html, ref = verified(store, request["url"], entry["receipt"]["version"])
        require(ref == entry["receipt"], "Earlier document changed")
        yield annotate(case, *REPORTS[case], normalize(html), dict(entry, request=request), ref["observed_at"])


def inventory():
    items = dict(primary=list(originals()), exhibits=list(attachments()), earlier=list(periodics()))
    records = [r for v in items.values() for r in v]
    require(len(records) == len({r["words"] for r in records}) == len({r["source"] for r in records}) == 26
            and len({r["accession"] for r in records}) == 21, "Document overlap outside exhibit parents")
    return dict(groups=items, inputs=[ORIGINAL, EXHIBITS, EARLIER], guidance_validity_inferred=False,
                targets_replaced=0, surprise_computed=False, **SAFETY)


def report(*, save=False):
    data = inventory()
    rows = [r for v in data["groups"].values() for r in v]
    return dict(proof=preserve(AREA, "context", data, save=save), unique=len(rows),
                by_case=Counter(r["i"] for r in rows), contexts=Counter(r["role"] for r in rows),
                documents_with_terms={key: sum(bool(r["locations"][key]) for r in rows) for key in SCAN},
                observed=[f(r["received"] for r in rows) for f in (min, max)], **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
