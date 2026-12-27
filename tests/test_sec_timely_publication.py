"""Synthetic signed table checks and public records for previously absent event cells."""
from copy import deepcopy
from datetime import date

import pytest

from deepstock.data.store import DataQualityError
from scripts import report_sec_timely_alignment as match
from scripts import report_sec_timely_earlier as prior
from scripts import report_sec_timely_exceptions as checks
from scripts import report_sec_timely_labels as words
from scripts import report_sec_timely_layouts as physical
from scripts import report_sec_timely_publication as audit
from scripts.report_sec_exhibit_only import token
from scripts.report_sec_periodic_coverage import read_tables


def test_two_printed_labels_do_not_establish_two_earnings_positions():
    grid = [[(0, 1, v)] for v in ("Net income per share", "Basic and diluted .13",
                                  "Basic weighted shares outstanding 1.0", "Adjusted diluted per share .24")]
    combined, shares, adjusted = words.summarize(grid)
    assert combined["kinds"] == ["basic", "diluted"] and combined["near"]
    assert shares["shares"] and not shares["hint"] and adjusted["restricted"]
    raw = "<html><table><tr><td>Basic</td></tr><tr><td>Diluted</td></tr></table></html>"
    pytest.importorskip("lxml.etree")
    doc = words.describe(raw, True)
    assert doc["visible"] == ["basic", "diluted"]
    result = words.profile({"x": doc})
    assert result["shared"] == 1 and not result["possible"] and not result["separate"]


def test_only_verified_empty_cells_can_be_projected():
    raw = [[(0, 2, "left"), (2, 4, None), (4, 5, "right")]]
    assert physical.project(raw, {(0, 1)}) == [[(0, 2, "left"), (2, 3, "right")]]
    with pytest.raises(DataQualityError):
        physical.project(raw, {(0, 0)})
    with pytest.raises(DataQualityError):
        physical.project([[(1, 2, "")]], set())


def test_full_dates_and_thirteen_month_span_are_not_interchangeable():
    table = [[(0, 3, "Three months ended"), (3, 5, "Nine months ended")],
             [(0, 1, "30 Sep 2024"), (1, 2, "30 Jun 2024"), (2, 3, "30 Sep 2023"), (3, 4, "30 Sep 2023")]]
    current, earlier = physical.span(table, 0, 1, date(2024, 11, 7))
    assert current == (date(2024, 9, 30), 0, 1) and earlier == (date(2023, 9, 30), 2, 3)
    for bad in ("Sep 30 2023", "Oct 2 2023", "Nov 7 2024", "Second Quarter"):
        copy = deepcopy(table)
        copy[1][1] = (1, 2, bad)
        with pytest.raises(DataQualityError):
            physical.span(copy, 0, 1, date(2024, 11, 7))
    assert physical.calendar("Feb. 3, 2024", None) == date(2024, 2, 3)
    assert physical.calendar("2023", "June 30") == date(2023, 6, 30)


@pytest.mark.parametrize("before,marker,number,after", [
    ("", "", ".50", ""), ("-", "$", "0.50", ""), ("(", "$", "0.50", ")"),
    ("", "$", "0.50", "%"), ("", "$", "0.5", ""), ("", "$", "(.50", ""),
    ("", "$", "(0.00)", ""), ("", "$", "1,234.00", ""), ("", "EUR", "0.50", ""),
])
def test_do_not_normalize_away_currency_scale_or_a_split_sign(before, marker, number, after):
    row = [(0, 1, before), (1, 2, marker), (2, 3, number), (3, 4, after)]
    with pytest.raises(DataQualityError):
        physical.number(row, 1, 3)


def sample():
    grid = [[] for _ in range(41)]
    grid[1] = [(1, 5, "Three Months Ended March 31,")]
    grid[2] = [(1, 3, "2024"), (3, 5, "2023")]
    for k, n in zip(physical.KINDS, physical.LINES[54], strict=True):
        grid[n] = [(0, 1, k.capitalize() + " loss per share"),
                   (1, 2, "$"), (2, 3, "(.73)"), (3, 4, "$"), (4, 5, "(0.63)")]
    return grid


def test_signed_loss_requires_both_negative_rows_and_the_same_printed_year_columns():
    grid = sample()
    results = physical.positions(54, grid, date(2024, 4, 30))
    assert results[1]["group"]["basic"]["amount"] == token("-0.63")
    row = dict(i=54, form="10-Q", version="ex", visible=True, accession="abc", cik=12, acceptance="2024-04-30",
               status="paired", readings=results)
    spec = prior.candidate(row)
    earlier = dict(i=54, cik=12, accession="abc", registration=match.pin(spec), original=match.pin(row), check=spec)
    cells = match.view(row, earlier)
    assert cells["paired"] and not cells["strict"] and cells["main"][0]["amount"] == token("-0.73")
    for name, value in (("version", "wrong"), ("acceptance", "2024-03-31"), ("cik", 23)):
        with pytest.raises(DataQualityError):
            match.view(dict(row, **{name: value}), earlier)
    for index, replacement in ((2, (2, 3, "0.73")), (0, (0, 1, "Adjusted basic loss per share")),
                               (1, (0, 2, "$")), (4, (4, 5, ".63"))):
        bad = deepcopy(grid)
        bad[37][index] = replacement
        with pytest.raises(DataQualityError):
            physical.positions(54, bad, date(2024, 4, 30))


@pytest.fixture(scope="module")
def sources():
    pages, _ = audit.observations()
    _, issued = read_tables()
    rows = audit.verified(audit.DOCS / audit.FILE, audit.PUBLIC)
    assert [int(r["index"]) for r in rows] == list(audit.LINES)
    return ({int(r["index"]): r for r in rows}, pages, issued,
            audit.packet()["records"], audit.evidence()["records"])


def example(sources, i):
    items, pages, issued, initial, later = sources
    row = items[i]
    view = dict(end=row["end"], paired=True)
    for section, prefix in (("main", ""), ("prior", "prior_")):
        view[section] = [dict(kind=k, form=row["form"], end=row[prefix + "end"],
                              amount=token(row[prefix + k] or "0.23")) for k in ("basic", "diluted")]
    event = dict(i=i, accession=pages[i]["accession"], acceptance=issued[i]["results_accepted_utc"])
    check = dict(i=i, sec=initial[i]["sec"], timing=later[i]["possible"], joint=bool(later[i]["joint"]))
    return deepcopy([row, pages[i], view, event, check, initial[i], later[i]])


def test_same_page_and_exact_windows_without_private_documents(sources):
    signed, slots = [], {}
    for i in audit.LINES:
        row, page, view, event, check, base, filing = example(sources, i)
        if audit.authorize(row, page, view):
            signed.append(i)
        slots[i] = audit.dates(i, event, check, row, page, base, filing)["joint"]
    assert signed == [11, 95, 111, 121, 165]
    assert [slots[i] for i in audit.LINES] == [[v, v] for v in (4748, 57831, 8844, 58322, 5582, 58385, 10800)]


@pytest.mark.parametrize("i,key,value", [
    (11, "form", "10-K"), (54, "reading", "syndicated"), (54, "basic", "-0.73"),
    (158, "diluted", "1.20"), (165, "zone", "EDT"), (111, "clock_et", "16:14"),
    (95, "prior_end", "2022-03-31"), (121, "source", "https://example.org"), (165, "basic", "0.55"),
])
def test_veto_a_changed_release_reading(sources, i, key, value):
    row, page, view, *_ = example(sources, i)
    with pytest.raises(DataQualityError):
        audit.authorize(dict(row, **{key: value}), page, view)


def test_amendments_or_a_secondary_attachment_must_not_create_new_intersections():
    q = dict(status="matched", earlier="verified", same_file=True, prior_coverage=False)
    notice = dict(amended=[], notice=0, results_amendment=0)
    clock = dict(joint=[100, 100])
    assert audit.assess(q, True, True, True, True, notice, clock)["joint"] == [100, 100]
    for changed in (dict(q, earlier="statement"), dict(q, status="different"), dict(q, same_file=False),
                    dict(q, prior_coverage=True)):
        assert audit.assess(changed, True, True, True, True, notice, clock)["joint"] is None
    for k in notice:
        assert not audit.assess(q, True, True, True, True, dict(notice, **{k: 1}), clock)["both"]
    for j in range(4):
        flags = [k != j for k in range(4)]
        assert not audit.assess(q, *flags, notice, clock)["joint"]


def test_long_fiscal_quarter_never_becomes_a_regular_period():
    initial = dict(state="unique", start="2022-10-30", end="2023-01-28")
    result = dict(current=dict(state="unique", start="2023-10-29", end="2024-02-03"), prior=initial, copy=initial)
    eps = {k: deepcopy(result) for k in physical.KINDS}
    assert not checks.duration(eps, checks.LONG)["regular"]
    with pytest.raises(DataQualityError):
        checks.duration(eps, checks.LONG.replace("14", "13"))
    eps["diluted"]["current"]["start"] = "2023-11-05"
    with pytest.raises(DataQualityError):
        checks.duration(eps, checks.LONG)


def test_keep_both_versions_of_a_prior_error():
    observed = dict(links=[dict(category="revision", table=56,
                               rows={k: {"exact_sum": True} for k in physical.KINDS})],
                    wording={"prior_revision": [1]}, opposite=[], documents=["p", "q"])
    terms = {k: dict(prior=dict(signed="0.78"), copy=dict(signed="0.81")) for k in physical.KINDS}
    assert checks.revision(observed, terms)["differences"]["basic"] == token("0.03")
    terms["basic"]["prior"]["signed"] = "0.81"
    with pytest.raises(DataQualityError):
        checks.revision(observed, terms)
