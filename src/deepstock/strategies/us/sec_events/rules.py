"""Rule-based text baselines for the 8-K hypotheses (no AI, no network).

These are the preregistered rule baselines that any AI feature must beat.
They read the filing's primary document text as filed and use fixed word
lists, so the same text always gives the same answer.
"""
from __future__ import annotations

import html
import re

ROLE = {
    "ceo": re.compile(r"\bchief\s+executive\s+officer\b|\bC\.?E\.?O\.?\b", re.I),
    "cfo": re.compile(r"\bchief\s+financial\s+officer\b|\bC\.?F\.?O\.?\b|\bprincipal\s+financial\s+officer\b", re.I),
}
DEPARTURE = re.compile(r"\bresign(?:s|ed|ation)?\b|\bterminat(?:e|ed|ion)\b|\bdepart(?:s|ed|ure)?\b|"
                       r"\bstep(?:s|ped)?\s+down\b|\bseparat(?:e|ed|ion)\b|\bdismiss(?:ed|al)?\b", re.I)
ABRUPT = re.compile(r"\beffective\s+immediately\b|\bwith\s+immediate\s+effect\b|\bimmediately\s+effective\b|"
                    r"\bterminated\b|\bfor\s+cause\b|\binterim\s+(?:chief|ceo|cfo|president)\b|\bacting\s+(?:chief|ceo|cfo)\b|"
                    r"\bdisagreement\b|\bleave\s+of\s+absence\b", re.I)
PLANNED = re.compile(r"\bretire(?:s|d|ment)?\b|\bsuccession\s+plan(?:ning)?\b|\bplanned\s+transition\b|"
                     r"\bpreviously\s+announced\b", re.I)
SCRIPT = re.compile(r"<(script|style)[^>]*>.*?</\1>", re.I | re.S)
TAG = re.compile(r"<[^>]+>")
BLOCK_TAG = re.compile(r"</?(?:p|div|br|tr|td|li|h[1-6])\b[^>]*>", re.I)
SPACE = re.compile(r"\s+")


def html_to_text(raw: str) -> str:
    text = SCRIPT.sub(" ", str(raw or ""))
    text = BLOCK_TAG.sub("\n", text)
    text = TAG.sub(" ", text)
    lines = (SPACE.sub(" ", line).strip() for line in html.unescape(text).splitlines())
    return "\n".join(line for line in lines if line)


ITEM_HEADING = re.compile(
    r"(?:^[ \t]*|(?<=[.!?])[ \t]+)Items?\s+(?P<item>\d{1,2}\.\d{2})\b"
    r"(?![ \t]*(?:of|in|above|below)\b)", re.I | re.M)
MIN_SECTION_CHARS = 40


def item_section(text: str, item: str, max_chars: int = 20_000, min_chars: int = MIN_SECTION_CHARS) -> str:
    """Body of the 'Item x.xx' section: from its heading to the next item heading.

    Every occurrence of the heading is tried in order and the first one
    followed by at least ``min_chars`` of text is used (a bare list of item
    headings is skipped). Returns "" when the section is absent or too short
    to parse; callers treat that as missing evidence.
    """
    headings = list(ITEM_HEADING.finditer(text))
    for index, match in enumerate(headings):
        if match["item"] != item:
            continue
        next_start = headings[index + 1].start() if index + 1 < len(headings) else len(text)
        body = text[match.end():min(next_start, match.end() + max_chars)]
        if len(body.strip(" \t\r\n.:-\u2013\u2014")) >= min_chars:
            return body
    return ""


def departure_rule(text: str) -> dict:
    """H2 rule baseline, applied only to the Item 5.02 section of the filed text.

    ``abrupt`` requires a CEO or CFO mention, a departure verb and an abrupt
    marker, and no planned-retirement marker, all inside Item 5.02. When the
    section is absent or unparseable, ``section_found`` is False and the
    classification fields are None (missing evidence, never a guess from
    another item's text).
    """
    section = item_section(text, "5.02")
    if not section:
        return {"section_found": False, "roles": None, "officer_departure": None, "abrupt_markers": None,
                "planned": None, "abrupt": None, "section_chars": 0}
    roles = sorted(r for r, p in ROLE.items() if p.search(section))
    departs = bool(DEPARTURE.search(section))
    abrupt_hits = sorted({m.group(0).lower() for m in ABRUPT.finditer(section)})
    planned = bool(PLANNED.search(section))
    officer_departure = bool(roles) and departs
    return {"section_found": True, "roles": ",".join(roles), "officer_departure": officer_departure,
            "abrupt_markers": ",".join(abrupt_hits), "planned": planned,
            "abrupt": officer_departure and bool(abrupt_hits) and not planned, "section_chars": len(section)}
