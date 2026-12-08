"""Loughran-McDonald word lists and tone (owner-approved free academic source, 2026-12-08).

The Master Dictionary marks category membership with the year a word was added
(a negative year marks removal). ``as_of_year`` keeps only words that were in
the category in that year, so a 2016 filing is scored with the 2016 lists.
The year semantics are checked against the dictionary documentation when the
file is pinned.
"""
from __future__ import annotations

import csv
import io
import re
from dataclasses import dataclass

CATEGORIES = ("Negative", "Positive", "Uncertainty", "Litigious", "Strong_Modal", "Weak_Modal", "Constraining")
TOKEN = re.compile(r"[A-Z]+(?:'[A-Z]+)?")


@dataclass(frozen=True)
class Lexicon:
    entries: dict[str, dict[str, int]]

    @classmethod
    def from_master_csv(cls, text: str) -> "Lexicon":
        reader = csv.DictReader(io.StringIO(text))
        missing = {"Word", *CATEGORIES}.difference(reader.fieldnames or [])
        if missing:
            raise ValueError(f"Master dictionary lacks columns {sorted(missing)}")
        entries = {}
        for row in reader:
            marks = {c: int(float(row[c] or 0)) for c in CATEGORIES}
            if any(marks.values()):
                entries[row["Word"].strip().upper()] = marks
        return cls(entries)

    def words(self, category: str, as_of_year: int) -> frozenset[str]:
        out = set()
        for word, marks in self.entries.items():
            mark = marks[category]
            if mark > 0 and mark <= as_of_year:
                out.add(word)
            elif mark < 0 and as_of_year < -mark:
                out.add(word)  # removed in |mark|; still listed before that year
        return frozenset(out)


def tokens(text: str) -> list[str]:
    return TOKEN.findall(str(text or "").upper())


def tone(text: str, lexicon: Lexicon, as_of_year: int) -> dict:
    """Counts per category and net tone (pos - neg) / (pos + neg)."""
    words = tokens(text)
    counts = {c: 0 for c in ("Negative", "Positive", "Uncertainty")}
    lists = {c: lexicon.words(c, as_of_year) for c in counts}
    for word in words:
        for category, members in lists.items():
            counts[category] += word in members
    pos, neg = counts["Positive"], counts["Negative"]
    return {"tokens": len(words), **{c.lower(): v for c, v in counts.items()},
            "net_tone": (pos - neg) / (pos + neg) if pos + neg else 0.0}
