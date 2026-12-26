"""Check explicit Item 5.02 wording and role links on the original host. Emit counts only."""
from __future__ import annotations

from collections import Counter, defaultdict
from hashlib import sha256
import json
import re

from deepstock.data.store import DataStore, ROOT, digest
from deepstock.strategies.us.sec_events import rules
from scripts.report_sec_departure_context import (
    LEDGER, PINS, RECEIPTS, checked_section, context, original_text, require, selected_records,
)

# The item parser leaves the text immediately after 5.02, including a possible "(b)".
LETTER = re.compile(r"^[ \t.:\-\u2013\u2014]*(?:5\.02[ \t]*)?\(([a-f])\)(?=\s|[.:\-]|$)", re.M | re.I)
INLINE = re.compile(r"\([bB]\)(?=\s|[.:]|$)")
OFFICER = "(?:" + "|".join(p.pattern for p in rules.ROLE.values()) + ")"
DIRECTOR = r"(?:a\s+)?(?:director\b|(?:member\s+of\s+)?(?:the\s+)?board(?:\s+of\s+directors)?\b)"
OWNER = r"(?:(?:(?:the\s+)?(?:company['\u2019]s|registrant['\u2019]s)|our|its|the|his|her)\s+)?"
PREFIX = r"(?:(?:interim|acting)\s+)?(?:(?:(?:executive\s+)?vice\s+)?president\s*(?:,|and|&)\s+)?"
JOB = r"(?:(?:the\s+|his\s+|her\s+)?(?:role|position|post|duties)\s+(?:as|of)\s+)?"
EXIT = (r"\b(?:(?:has\s+|had\s+)?(?:resigned|stepped\s+down|departed)|"
        r"(?:is\s+|was\s+|has\s+been\s+)(?:terminated|dismissed)|"
        r"(?:will\s+|to\s+)(?:resign|step\s+down|depart)|resigns|steps\s+down|"
        r"resignation|termination|departure|dismissal)\b")
ACTIVE = (r"\b(?:(?:has\s+|had\s+)?(?:resigned|stepped\s+down|departed)|"
          r"(?:is\s+|was\s+|has\s+been\s+)(?:terminated|dismissed)|"
          r"will\s+(?:resign|step\s+down|depart)|resigns|steps\s+down)\b")
JOIN = r"\s+(?:from|as)\s+" + JOB + OWNER
APPOINT = r"\b(?:appointed|appoints|named|elected|designated|succeed(?:s|ed)?)\b"
CLAUSE = r"[^.!?;:\n]{0,48}"
# Narrow English title-case pattern. Exclude job, board and boilerplate words.
NONPERSON = (r"(?:Chief|Executive|Financial|Officer|Interim|Acting|Director|Directors|Company|Our|The|"
             r"President|Board|Management|Committee|Effective|Immediately|New|Registrant|Chairman|"
             r"Resignation|Appointment|Separation|Agreement|Senior|Vice|Section|Employment|General|Counsel|"
             r"Corporation|Departure|Certain|Item|Upon|Mr|Mrs|Dr|Ms|Former|Treasurer|Secretary|Principal|Member)")
WORD = r"(?!" + NONPERSON + r"\b)[A-Z][a-z]{1,25}(?:[-'\u2019][A-Z]?[a-z]{1,24})?"
NAME = (r"\b(?P<name>" + WORD + r"(?:\s+(?:[A-Z]\.|" + WORD + r")){0,2}\s+" + WORD +
        r"(?:,?\s+(?:Jr\.|Sr\.|III|II))?)")
TITLE = OWNER + PREFIX + OFFICER
DESCRIBE = r",?\s+(?:(?:who\s+(?:is|was)|as)\s+)?"
PRE = re.compile(EXIT + JOIN + PREFIX + OFFICER, re.I)
POST = re.compile(OFFICER + r"\s*,?\s+" + ACTIVE, re.I)
BOARD = re.compile(EXIT + JOIN + DIRECTOR + "|" + DIRECTOR + r"\s*,?\s+" + ACTIVE, re.I)
APPOINTMENT = re.compile(APPOINT + CLAUSE + OFFICER + "|" + OFFICER + CLAUSE + APPOINT, re.I)
NAMED = (
    re.compile(NAME + r"(?i:" + DESCRIBE + TITLE + r"\s*,?\s+" + ACTIVE + r")"),
    re.compile(NAME + r"(?i:\s+" + ACTIVE + JOIN + PREFIX + OFFICER + r")"),
)


def links(section):
    """Count explicit grammar, without assigning a person, sentiment or event outcome."""
    letters = list(LETTER.finditer(section))
    labels = {hit[1].lower() for hit in letters}
    slices = [(m.end(), letters[j + 1].start() if j + 1 < len(letters) else len(section))
              for j, m in enumerate(letters) if m[1].lower() == "b"]
    hits = [m for rx in (PRE, POST) for m in rx.finditer(section)]
    names = [m for rx in NAMED for m in rx.finditer(section)]
    for m in names:
        require(m["name"] == section[m.start("name"):m.end("name")]
                and any(m.start() <= hit.start() and hit.end() <= m.end() for hit in hits),
                "Name pattern is not attached to an explicit role and departure")
    named_b = any(start <= m.start() and m.end() <= stop for m in names for start, stop in slices)
    explicit_b = any(start <= m.start() and m.end() <= stop for m in hits for start, stop in slices)
    roles = {role for role, pat in rules.ROLE.items() if any(pat.search(m[0]) for m in hits)}
    nearby = any(APPOINTMENT.search(line) for line in section.splitlines())
    director = bool(BOARD.search(section))
    no_leading = not labels
    leading = {m.start(1) - 1 for m in letters}
    inline = any(m.start() not in leading for m in INLINE.finditer(section))
    flags = dict(records=True, leading_b="b" in labels, other_letters=bool(labels) and "b" not in labels,
                 no_letter=no_leading, inline_b=inline, explicit_officer=bool(hits), named_officer=bool(names),
                 ceo="ceo" in roles, cfo="cfo" in roles, both_roles=len(roles) == 2,
                 explicit_in_b=explicit_b, named_in_b=named_b, director=director, director_only=director and not hits,
                 appointment=nearby, appointment_without_role_link=nearby and not hits)
    return Counter({k: int(v) for k, v in flags.items()})


def groups(previous):
    yield "all"
    if previous["only_disagreement"]:
        yield "disagreement"
        if previous["negative_all"]:
            yield "negated_all"
    if previous["only_termination"]:
        yield "termination"
        if previous["conditional_all"]:
            yield "conditional_all"


def report(root, store):
    records = selected_records(root)
    totals = defaultdict(Counter)
    receipts = []
    for row in records:
        text, receipt = original_text(root, store, row)
        receipts.append(receipt)
        section = checked_section(text, row)
        previous, _ = context(section)
        audit = links(section)
        for name in groups(previous):
            totals[name].update(audit)
    evidence = sha256(json.dumps(sorted(receipts), separators=(",", ":")).encode()).hexdigest()
    require(evidence == RECEIPTS and digest(root / LEDGER) == PINS[LEDGER], "Primary evidence or ledger changed")
    require({k: v["records"] for k, v in totals.items()} == dict(all=1280, disagreement=168, negated_all=163,
            termination=354, conditional_all=94), "Different fixed H2 groups")
    for counts in totals.values():
        require(counts["leading_b"] + counts["other_letters"] + counts["no_letter"] == counts["records"]
                and counts["named_in_b"] <= counts["named_officer"] <= counts["explicit_officer"]
                and counts["explicit_officer"] == counts["ceo"] + counts["cfo"] - counts["both_roles"],
                "Inconsistent role partition")
    return dict(groups=totals, receipt_index=evidence, holdout_locked=True, returns_evaluated=False,
                selection_changed=False, trials_run=0, orders_authorized=False)


if __name__ == "__main__":
    source = ROOT / "artifacts/research/us_sec_event_history"
    print(json.dumps(report(source, DataStore(ROOT)), sort_keys=True, allow_nan=False))
