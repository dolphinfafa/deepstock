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
SPACE = re.compile(r"\s+")


def html_to_text(raw: str) -> str:
    text = SCRIPT.sub(" ", str(raw or ""))
    text = TAG.sub(" ", text)
    return SPACE.sub(" ", html.unescape(text)).strip()


def item_section(text: str, item: str, max_chars: int = 20_000) -> str:
    """Text from the 'Item x.xx' heading to the next item heading (or a bounded slice)."""
    pattern = re.compile(r"\bItem\s+" + re.escape(item) + r"\b", re.I)
    match = pattern.search(text)
    if not match:
        return ""
    rest = text[match.end():]
    following = re.search(r"\bItem\s+\d\.\d{2}\b", rest, re.I)
    return rest[: following.start() if following else max_chars][:max_chars]


def departure_rule(text: str) -> dict:
    """H2 rule baseline on the Item 5.02 section: CEO/CFO departure and abrupt vs planned.

    ``abrupt`` requires a CEO or CFO mention, a departure verb and an abrupt
    marker, and no planned-retirement marker.
    """
    section = item_section(text, "5.02") or text[:20_000]
    roles = sorted(r for r, p in ROLE.items() if p.search(section))
    departs = bool(DEPARTURE.search(section))
    abrupt_hits = sorted({m.group(0).lower() for m in ABRUPT.finditer(section)})
    planned = bool(PLANNED.search(section))
    officer_departure = bool(roles) and departs
    return {"roles": ",".join(roles), "officer_departure": officer_departure, "abrupt_markers": ",".join(abrupt_hits),
            "planned": planned, "abrupt": officer_departure and bool(abrupt_hits) and not planned,
            "section_chars": len(section)}
