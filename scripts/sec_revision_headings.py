"""Cited statement headings in the seven original 8-K exhibits. No amount used to select any cell."""
from __future__ import annotations

from typing import NamedTuple


class Section(NamedTuple):
    basis: str
    first_row: int
    prefix: tuple[str, ...]
    labels: tuple[tuple[str, str], ...]


class Cite(NamedTuple):
    table: int
    form: str
    period_row: int
    duration: str
    periods: tuple[str, str]
    columns: tuple[tuple[int, int], tuple[int, int]]
    dates: tuple[str, str]
    precision: str
    sections: tuple[Section, ...]


BOTH = (("basic", "Basic"), ("diluted", "Diluted"))
GE = (("diluted", "Diluted earnings (loss) per share"), ("basic", "Basic earnings (loss) per share"))
NET = "Net income per share:"
COMPARISONS = {
    13: Cite(4, "10-K", 2, "Twelve months ended December 31", ("2023", "2022"), ((21, 24), (27, 30)),
             ("2023-12-31", "2022-12-31"), "day",
             (Section("continuing_only", 44, ("Per-share amounts - earnings (loss) from continuing operations",), GE),
              Section("total", 47, ("Per-share amounts - net earnings (loss)",), GE))),
    17: Cite(3, "10-K", 3, "Year-to-date December 31,", ("2023", "2022"), ((21, 27), (27, 33)),
             ("2023-12-31", "2022-12-31"), "ytd",
             (Section("ytd", 9, (), (("diluted", "GAAP net income per diluted share"),)),)),
    28: Cite(6, "10-Q", 1, "Three Months Ended", ("December 29, 2023", "December 30, 2022"),
             ((3, 6), (9, 12)), ("2023-12-29", "2022-12-30"), "day",
             (Section("total", 25, ("Net loss per common share:",), BOTH),)),
    106: Cite(5, "10-K", 1, "Fiscal Year", ("2024", "2023"), ((21, 24), (27, 30)),
              ("2024-06-30", "2023-06-30"), "year",
              (Section("total", 28, ("Earnings/(Loss) per common share attributable to Cardinal Health, Inc.:",),
                       BOTH),)),
    122: Cite(8, "10-Q", 1, "Three Months Ended July 31,", ("2024", "2023"), ((3, 6), (9, 12)),
              ("2024-07-31", "2023-07-31"), "day",
              (Section("total", 20, (), (("diluted", "Earnings per share - diluted*"),)),)),
    165: Cite(3, "10-Q", 1, "THREE MONTHS ENDED", ("30 SEP 2024", "30 SEP 2023"), ((3, 6), (15, 18)),
              ("2024-09-30", "2023-09-30"), "day",
              (Section("total", 20, ("Net income per common and common equivalent shares:",), BOTH),)),
    191: Cite(4, "10-Q", 1, "Three Months Ended", ("September 29, 2024", "September 24, 2023"),
              ((3, 6), (15, 18)), ("2024-09-29", "2023-09-24"), "day",
              (Section("pre_split", 19, ("Pre-split:", NET), BOTH),
               Section("post_split", 27, ("Post-split:", NET), BOTH))),
}
# Distinguish the repeated per-share presentation in the net income row of the reconciliation.
YTD_CHECK = Cite(26, "10-K", 3, "Per Diluted Share Year-to-date December 31,", ("2023", "2022"),
                 ((21, 24), (27, 30)), ("2023-12-31", "2022-12-31"), "ytd",
                 (Section("ytd_repeated", 5, (), (("diluted", "Net income"),)),))
