"""Window limits, public anchors, original links and sequence-one identity."""
from datetime import date

import pytest

from deepstock.data.store import DataQualityError
from scripts import report_us_live_amendments as audit


def clock(d):
    return f"2026-12-{d:02d}T17:00:00+00:00"


def observations(days):
    rows = [dict(cik=8, kind="agreement", public=clock(day), key=str(n), tags=[], sample="included",
                 amendment=False, tied=False) for n, day in enumerate(days)]
    baseline = audit.anchor(rows, "public")
    for r in rows:
        result = baseline[r["key"], 8]
        r.update(original=result["first"], checks={"public": result})
    return rows


def test_prior_anchor_can_propagate_beyond_left_edge():
    assert audit.prior_days(date(2026, 12, 4)) == {1: date(2026, 12, 3), 2: date(2026, 12, 2), 3: date(2026, 12, 1)}
    cases = audit.boundary(observations([4, 9, 10]))
    assert cases[0]["first_changed"] == cases[1]["first_changed"] == cases[2]["first_changed"] == [1, 2, 3]
    assert not cases[1]["left"] and not cases[2]["left"]
    stats = audit.sensitivity(cases)
    assert stats["first"] == 2 and stats["lower"] == 1 and stats["upper"] == 2
    assert stats["propagated"] == 2 and stats["next_sensitive"] == 1


def test_parent_identity_can_change_without_first_status():
    cases = audit.boundary(observations([4, 7]))
    assert cases[1]["parent_changed"] == [1, 2, 3]
    assert cases[1]["first_changed"] == [3]
    with pytest.raises(DataQualityError):
        audit.boundary(observations([4, 4]))
    with pytest.raises(DataQualityError):
        audit.scenarios(observations([9, 4]))


def test_incomplete_header_and_item_match_are_not_linked():
    a = dict(cik=1, choices=[], rule="original_not_found", completed="original_not_found", later=[])
    original = dict(form="8-K", amendment=False, complete=True, accepted=clock(4), items=["5.02"], parsed=clock(4),
                    period="2026-12-03", filers=[1])
    now = dict(original, form="8-K/A", amendment=True, accepted=clock(7), parsed=clock(7), items=["5.02", "9.01"])
    others = {"unverified": dict(original, complete=False), "wrong": dict(original, period="2026-12-02"),
              "extra": dict(original, items=["9.01"]), "after": dict(original, accepted=clock(8)),
              "other": dict(original, filers=[2])}
    r = audit.audit_link(now, others, a, clock(7))
    assert r["earlier_period"] and r["candidates"] == ["extra", "unverified", "wrong"]
    assert r["overlap"] == ["unverified", "wrong"] and r["replay_overlap"] == ["unverified"]
    assert not r["at_link"] and not r["by_end"]
    with pytest.raises(DataQualityError):
        audit.audit_link(now, others, dict(a, choices=["wrong"]), clock(7))


def test_primary_file_bound_to_exact_form_sequence_and_accession():
    key = "0000000001-26-000111"
    url = audit.sec_edgar.header_url(1, key)
    raw = ('<DOCUMENT>\n<TYPE>8-K/A\n<SEQUENCE>1\n<FILENAME>one.htm\n'
           '<a href="one.htm">Document 1 - file: one.htm</a>\n</DOCUMENT>')
    assert audit.primary(raw, url, key, 1).endswith("/one.htm")
    for bad in (raw + raw, raw.replace("8-K/A", "8-K"), raw.replace("one.htm", "../file.htm"),
                raw.replace("one.htm", "wrong.htm", 1), raw.replace("<SEQUENCE>1", "<SEQUENCE>2")):
        with pytest.raises(DataQualityError):
            audit.primary(bad, url, key, 1)
    with pytest.raises(DataQualityError):
        audit.primary(raw, url + "x", key, 1)
