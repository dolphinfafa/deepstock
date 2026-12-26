"""Check unambiguous 8-K comparisons, duration, signs and separate release sessions."""
from datetime import date

import pytest

from deepstock.data.store import DataQualityError
from deepstock.strategies.us.sec_events import sessions
from scripts.report_sec_exhibit_eps import scan
from scripts.report_sec_exhibit_history import clock, comparison, original_columns, within_year
from scripts.report_sec_exhibit_pairs import exhibit


def original():
    return ("<html><body><table>"
            "<tr><th></th><th colspan='2'>Quarter ended March 31, 2024</th>"
            "<th colspan='2'>Quarter ended March 31, 2023</th></tr>"
            "<tr><th>Net income per share</th></tr>"
            "<tr><td>Basic</td><td>$</td><td>2.23</td><td>$</td><td>(3.45)</td></tr>"
            "<tr><td>Diluted</td><td>$</td><td>(2.20)</td><td>$</td><td>(3.40)</td></tr>"
            "</table></body></html>")


def parts(cells):
    return original_columns(cells, "10-Q", "2024-03-31", "2023-03-31")


def test_original_comparison_uses_distinct_columns_and_signed_values():
    raw = original()
    main, older, reason = parts(scan(raw)["cells"])
    assert reason == "located" and exhibit(raw, main) == exhibit(raw, older) == "verified"
    assert {x["row"] for x in main} == {x["row"] for x in older}
    target = {k: dict(prior=dict(state="unique", signed=v)) for k, v in (("basic", "-3.45"), ("diluted", "3.40"))}
    assert comparison(older, target, "prior") == {"basic": "same", "diluted": "different"}
    assert parts(main + older + [older[0]])[2] == "multiple"
    assert parts(main + [dict(x, column=main[0]["column"]) for x in older])[2] == "overlap"
    assert parts(main + [dict(older[0], row=8), older[1]])[2] == "missing_date"
    assert parts(main + [dict(older[0], column=[9, 10]), older[1]])[2] == "different_positions"
    assert parts(main + [dict(o, form="10-K") for o in older])[2] == "missing_date"
    with pytest.raises(DataQualityError):
        parts(main[:1] + older)


def test_both_eps_terms_must_cover_same_dates_and_duration():
    def pair(start):
        return {k: {"prior": dict(start=start, end="2022-12-31", state="unique")} for k in ("basic", "diluted")}

    assert within_year("10-Q", pair("2022-10-01"), "prior", "2022-12-31") == "2022-10-01"
    assert not within_year("10-Q", pair("2022-09-25"), "prior", "2022-12-31")
    assert not within_year("10-Q", pair("2022-10-01"), "prior", "2023-12-31")
    a = pair("2022-10-01")
    a["basic"]["prior"]["start"] = "2022-10-02"
    assert not within_year("10-Q", a, "prior", "2022-12-31")
    assert within_year("10-K", pair("2022-01-01"), "prior", "2022-12-31") == "2022-01-01"


def test_periodic_clock_stays_later_across_a_weekend():
    day = date(2024, 4, 26)
    row = dict(accepted="2024-04-26T10:00:00+00:00", cutoff=sessions.decision_cutoff(day).isoformat(), possible=False)
    pair = dict(session=day.isoformat(), current=dict(accepted="2024-04-26T18:30:00+00:00", filed="2024-04-26"),
                candidates=[dict(accepted="2023-04-26T11:00:00+00:00", filed="2023-04-26")])
    result = clock(row, pair, None)
    assert result["earlier_possible"] and result["current"] == "2024-04-29" and result["sessions"] == 1
    with pytest.raises(DataQualityError):
        clock(dict(row, possible=True), pair, None)
    with pytest.raises(DataQualityError):
        clock(dict(row, cutoff="2024-04-26T13:01:00+00:00"), pair, None)
