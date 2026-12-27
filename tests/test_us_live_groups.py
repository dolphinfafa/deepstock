"""First-event grouping, timing and parent linkage stay independent of outcomes."""
from datetime import date

import pytest

from scripts.report_sec_pilot_delivery import DataQualityError, parse_utc
from scripts.report_us_live_groups import anchor, candidates, elapsed, links, read_events, reconcile, summary


def clock(day, hour=15):
    return f"2026-12-{day:02d}T{hour:02d}:00:00+00:00"


def fact(*, period="2026-12-02", amendment=False, items=("5.02",), parsed=7):
    return dict(period=period, amendment=amendment, items=list(items), parsed=clock(parsed), filers=[1],
                accepted=clock(7 if amendment else 4), public=clock(7 if amendment else 4),
                form="8-K/A" if amendment else "8-K", kind="officer_director_change", sample="included")


def test_unseen_or_generic_original_cannot_establish_link():
    a = fact(amendment=True, items=("5.02", "7.01", "9.01"))
    articles = [("late", fact(parsed=9)), ("irrelevant", fact(items=("7.01", "9.01"))),
                ("period", fact(period="2026-12-01")), ("amendment", fact(amendment=True)),
                ("future", dict(fact(), accepted=clock(8)))]
    assert candidates(a, articles, parse_utc(clock(8))) == ("original_not_found", [])
    assert candidates(a, articles, None) == ("cik_item_period", ["late"])
    assert candidates(a, articles + [("b", fact())], None) == ("ambiguous_original", ["b", "late"])
    assert candidates(dict(a, period=None), articles, None) == ("no_period_of_report", [])


def test_issuer_isolation_and_no_retroactive_parent():
    facts = {"a": dict(fact(amendment=True), filers=[1, 2]), "late": fact(parsed=9),
             "original": dict(fact(), filers=[2])}
    one = dict(accession="a", cik=1, linked_at_utc=clock(7), rule="original_not_found", original_accession=None)
    two = dict(one, cik=2, rule="cik_item_period", original_accession="original")
    found = links(facts, [one, two])
    assert found["a", 1]["later"] == ["late"] and not found["a", 1]["original"]
    assert found["a", 2]["original"] == "original"
    for rows in ([one], [one, one], [dict(two, cik=1), two], [dict(one, linked_at_utc=clock(4)), two]):
        with pytest.raises(DataQualityError):
            links(facts, rows)


def entry(code, day, *, cik=1, first=True, amendment=False, assigned=None):
    return dict(key=code, cik=cik, kind="material_agreement", assigned=clock(assigned or day), public=clock(day),
                ready=clock(day), amendment=amendment, original=first, bucket="overnight", preassigned=False,
                before_cut=True)


def test_window_is_anchored_and_not_extended_by_subsequent_events():
    rows = [entry("start", 4), entry("a", 8, first=False), entry("b", 9, first=False), entry("end", 10)]
    checked = reconcile(rows)
    assert checked[2]["checks"]["assigned"]["parents"] == ["start"]
    assert checked[3]["checks"]["assigned"]["parents"] == []
    totals = summary(checked)
    assert totals["first"] == 2 and totals["subsequent"] == 2
    assert totals["left"] == 2 and totals["left_first"] == 1


def test_preserve_ties_and_multi_party_filings():
    rows = [entry("a", 8), entry("b", 8), entry("a", 8, cik=2), entry("next", 9, first=False)]
    totals = summary(reconcile(rows))
    assert totals["same_clock"] == 2 and totals["multiple"] == 1
    assert (totals["links"], totals["filings"], totals["filings_first"]) == (4, 3, 2)
    with pytest.raises(DataQualityError, match="Duplicate"):
        anchor(rows + rows[:1], "public")


def test_an_orphan_amendment_is_never_an_anchor():
    a, b = entry("a", 7, first=False, amendment=True), entry("b", 8)
    check = summary(reconcile([a, b]))
    assert check["first"] == 1 and check["subsequent"] == 0
    with pytest.raises(DataQualityError, match="first"):
        reconcile([dict(a, original=True)])


def test_late_discovery_can_change_first_status():
    a, b = entry("a", 7, assigned=9), entry("b", 8)
    result = summary(reconcile([b, a]))
    assert result["changed"] == result["changed_first"] == {"public": 1, "ready": 1}
    assert elapsed(date(2026, 12, 23), date(2026, 12, 28)) == 1
    with pytest.raises(DataQualityError, match="Inverted"):
        elapsed(date(2026, 12, 8), date(2026, 12, 7))


def test_event_at_cutoff_and_secondary_item():
    evidence = dict(fact(items=("2.02", "5.02")), public=clock(7, 13), details=clock(7, 14), parsed=clock(7, 14))
    case = dict(public=clock(7, 13), first=clock(7, 13), details=clock(7, 14), ready=clock(7, 14),
                session="2026-12-08", public_day="2026-12-07", channel="atom")
    row = dict(accession="x", cik=1, first_observed_at_utc=case["first"], sec_public_at_utc=case["public"],
               details_available_at_utc=case["details"], availability_at_utc=case["ready"], assigned_at_utc=clock(7),
               session_date=case["session"], public_session_date=case["public_day"], first_channel="atom",
               timing="intraday", event_type=evidence["kind"], items="5.02,2.02", bucket="late_observed", cluster_first=1)
    got, = read_events({"x": evidence}, {}, [row], {"x": case})
    assert got["tags"] == ["2.02", "5.02"] and got["before_cut"] and not got["preassigned"]
    for alt in (dict(row, items="2.02,5.02"), dict(row, bucket="overnight"), dict(row, assigned_at_utc=clock(7, 13))):
        with pytest.raises(DataQualityError):
            read_events({"x": evidence}, {}, [alt], {"x": case})
