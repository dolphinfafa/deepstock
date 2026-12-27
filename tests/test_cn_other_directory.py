"""Regression checks for limited, point-in-time directory completion."""
from datetime import datetime, timezone
import json

import httpx
import pytest

from deepstock.data.store import DataQualityError
from scripts.cn_other_directory import (
    API, BUDGET, add, gaps, limit, requests_needed, unresolved, verify_attempts,
)

C, P, D = "000001", "20191231", "20200401"
PATH = "finalpage/2020-04-01/123456.PDF"
LINE = [C, PATH, "title", int(datetime(2020, 4, 1, tzinfo=timezone.utc).timestamp()) * 1000, 32, "a1"]


def sample(exact, gaps_=()):
    return dict(code=C + ".SZ", normal=True, cutoff="20200601",
                terms={"annual": dict(publication=D, period=P, status="absent" if not exact else "sole",
                                      missing=False, gaps=gaps_, exact=exact, same_day=[], series=exact)})


def test_incomplete_span_limits():
    rows = [sample([], [["20200201", "20200331"]]), sample([], [["20200101", "20200131"]])]
    assert gaps(rows) == [[C, "20200101", "20200331"]]
    assert gaps([sample([PATH])]) == []


def test_unfiltered_complete_receipt_only():
    key = ["dir", C, "org", D, D, "", ""]
    rows = [sample([]), sample([]), sample([PATH])]
    assert requests_needed(rows, {"1": dict(key=key, status="complete")}) == ([(C, D)], [])
    for modified in [dict(key=key, status="partial"), dict(key=key[:-1] + ["keyword"], status="complete"),
                     dict(key=key[:-2] + ["category", ""], status="complete")]:
        assert requests_needed(rows, {"1": modified})[1] == [(C, D)]


def test_calendar_and_conflicting_metadata():
    store = {}
    add([LINE], {C: {P: D}}, C, "a1", D, D, store, "0")
    assert not store
    windows = {C: {P: "20200402"}}
    add([LINE], windows, C, "a1", D, D, store, "1")
    add([LINE], windows, C, "a1", D, D, store, "2")
    assert store[PATH] == [LINE, ["1", "2"]]
    with pytest.raises(DataQualityError, match="Conflicting"):
        add([[*LINE[:4], 16, "a1"]], windows, C, "a1", D, D, store, "3")
    with pytest.raises(DataQualityError, match="Different"):
        add([LINE], windows, C, "bad", D, D, store, "1")


def test_match_ambiguity_not_coerced():
    cases = unresolved([sample([]), sample([PATH])], {}, {})
    assert len(cases) == 1 and cases[0]["exact"] == []
    with pytest.raises(DataQualityError, match="Unmatched"):
        unresolved([sample([PATH, "second"])], {}, {})


def test_refused_invalid_or_over_budget_request(tmp_path):
    with pytest.raises(DataQualityError):
        limit(tmp_path, httpx.Request("GET", API))
    p = tmp_path / "attempts"
    p.mkdir()
    for i in range(BUDGET):
        (p / f"{i:03d}.json").write_text("{}")
    with pytest.raises(DataQualityError, match="reserve"):
        limit(tmp_path, httpx.Request("POST", API))
    (tmp_path / "refused.json").write_text("{}")
    with pytest.raises(DataQualityError, match="rejected"):
        limit(tmp_path, httpx.Request("POST", API))


def test_too_close_fails_even_after_resume(tmp_path):
    folder = tmp_path / "attempts"
    folder.mkdir()
    for n in (0, 1):
        file = folder / f"{n:03d}.json"
        file.write_text(json.dumps(dict(start=f"2026-12-27T14:00:0{n}+00:00", query=str(n))))
    with pytest.raises(DataQualityError, match="pacing"):
        verify_attempts(tmp_path, {})
