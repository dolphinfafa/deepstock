"""Boundary checks for the eight retained SEC decision clocks on the server's ordinary news sample."""
from copy import deepcopy

import pytest

from deepstock.data.store import DataQualityError
from scripts import report_sec_timely_news as news


def fixture():
    source = dict(i=95, day="2024-04-25", accession="issuer", sec=[8844, 8844], release=[10740, 10800])
    filing = dict(i=95, initial=news.pin(source), periodic=[8904, 8904], joint=[8844, 8844], latest="sec")
    seen = dict(i=95, accession="issuer", joint=True, requests=[["one", "when", "later"]], paired=False,
                nonempty=[], articles=[])
    return [95, dict(timed=True, joint=True, paired=False), seen, source, filing, []]


def test_empty_ticker_search_is_preserved():
    row = news.aligned(*fixture())
    assert row["requests"] == 1 and not row["articles"] and row["tier"] == "timely"
    assert len(news.CASES) == 8 and len({v[0] for v in news.CASES.values()}) == 7


@pytest.mark.parametrize("idx,key,value", [
    (4, "periodic", [9000, 9000]), (3, "release", [10740, 10741]), (2, "paired", True),
    (1, "timed", False), (2, "requests", []), (2, "articles", [["a", "when", "later"]]),
    (2, "nonempty", [["a", "when", "equal"]]),
])
def test_changing_a_binding_time_or_receipt_is_not_permitted(idx, key, value):
    a = fixture()
    a[idx][key] = value
    with pytest.raises(DataQualityError):
        news.aligned(*a)


def test_markers_must_be_on_same_early_record_with_the_issuer_tags():
    base = dict(early=True, lead=True, eps=True, amount=True, issuer_only=True, direct=False, consensus=True)
    articles = [dict(base, eps=False), dict(base, amount=False), dict(base, issuer_only=False),
                dict(base, early=False, direct=True)]
    assert news.figures(articles)["all_markers"] == 0
    assert news.figures(articles + [base])["all_markers"] == 1


def test_preserve_direct_release_separately():
    args = fixture()
    a = dict(index=95, early=False, lead=False, eps=True, amount=True, issuer_only=True, consensus=True,
             timed=True, joint=True, direct=True, timing="release_minute")
    args[2]["articles"].append(["one", "when", "later"])
    args[5].append(a)
    initial = deepcopy(args)
    result = news.aligned(*args)
    assert not result["before"] and result["direct"] == 1 and args == initial
    args[5][0]["early"] = True
    with pytest.raises(DataQualityError):
        news.aligned(*args)
