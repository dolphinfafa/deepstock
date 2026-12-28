"""Retain inconclusive endpoints and disputed dates with no observed balance match."""
import pytest

from deepstock.data.store import DataQualityError


from scripts.report_cn_monthly_third_timing import EXCLUDED, ISSUER, SYMBOL, compare, links, mark, predicted


@pytest.mark.parametrize("limits,display,result", [
    ((10000, 10000), 200, "all"), ((10000, 10001), 201, "outside"), ((10000, 10051), 199, "edge"),
    ((10000, 10051), 202, "outside"), ((10000, 12000), 187, "open"),
])
def test_endpoints(limits, display, result):
    assert predicted(200, limits, lambda q: q == display) == result


def test_lot_effect_retains_both_results():
    entry = dict(lots=mark(ISSUER, EXCLUDED, "lots", 2), rate=mark(ISSUER, EXCLUDED, "turnover", 200))
    result = compare(EXCLUDED, 151, entry, {"a": (10000, 10000)})
    assert result == {"shares": {"a": "outside"}, "lots": {"a": "all"}}
    with pytest.raises(DataQualityError):
        compare(EXCLUDED, 148, entry, {"a": (10000, 10000)})
    with pytest.raises(DataQualityError):
        predicted(0, (1, 1), lambda q: False)


def test_repeated_dates_keep_separate_cutoffs():
    records = [dict(issuer=SYMBOL, day=EXCLUDED)]
    months = [dict(issuer=SYMBOL, cutoff=str(i), single=False, normal=i <= 7,
                   dated=[[0, 20*i, "unresolved"]]) for i in range(12)]
    result = links(dict(records=records, months=months))
    assert sum(r["normal"] for r in result) == 8 and len(result) == 12
    for edit in (dict(issuer="b"), dict(single=True), dict(dated=[[0, 250, "unresolved"]]), dict(cutoff="2")):
        with pytest.raises(DataQualityError):
            links(dict(records=records, months=[dict(months[0], **edit)]+months[1:]))
