"""Independently dated annual matches to interim comparative, current and before columns."""
import pytest

from deepstock.data.store import DataQualityError
from scripts import cn_comparative_repetition as repetition
from scripts.cn_release_stream import amount


def item(rows, period, stamp, **opts):
    info = dict(code="000122", period=period, stamp=stamp, label="unmarked", publisher="direct",
                complete=True, legal="a" * 64, warnings=[], native_warnings=[], scope_blocked=[], signed_blocked=[],
                native=repetition.amounts([r for r in rows if r[0] == "native"]), combined=repetition.amounts(rows))
    return dict(info, **opts)


def example(value=100, role=1, year=None, multi=False):
    values = list(map(amount, [11, 12, 13]))
    values[role] = amount(value)
    rows = {"annual": [["native", 2, "statement", amount(value), None, None]],
            "interim": [["native", 3, "explicit_before_first", *values]]}
    if multi:
        rows["interim"].append(["layout", 5, "dated_four", values[0], values[1], None])
    papers = {"annual": item(rows["annual"], "20151231", "20160423"),
              "interim": item(rows["interim"], "20160331", "20160426")}
    papers["annual"].update(year or {})
    return papers, rows


@pytest.mark.parametrize("i, role", list(enumerate(repetition.KINDS)))
def test_same_signed_annual_value_identifies_one_specific_column(i, role):
    result = repetition.compare(*example(-14, i))
    match, = result["interim"]
    assert match["order"] == "prior" and not match["zero"] and match["kind"] == role
    assert match["levels"] == list(repetition.LEVELS) and match["same_name"]


def test_separate_locations_cannot_duplicate_a_document():
    records = repetition.compare(*example(multi=True))
    stats = repetition.summarize(records)
    assert stats["observations"] == 2 and stats["annual"] == stats["interim"] == 1
    assert stats["documents"]["compared/prior/nonzero/any"] == 1
    assert "native" not in records["interim"][1]["levels"]


@pytest.mark.parametrize("stamp, order", [("20160426", "same"), ("20160427", "later"), ("20160425", "prior")])
def test_publication_order_and_zero_are_independent(stamp, order):
    match, = repetition.compare(*example(0, year={"stamp": stamp}))["interim"]
    assert match["order"] == order and match["zero"]


@pytest.mark.parametrize("warning", [
    dict(label="revised"), dict(warnings=["quarter_warning"]), dict(legal="b" * 64), dict(publisher="name_only"),
])
def test_unverified_coincidence_remains_visible(warning):
    match, = repetition.compare(*example(year=warning))["interim"]
    assert not match["levels"] and match["kind"] == "compared"


def test_signed_positions_reject_wrong_direction_or_scope():
    match, = repetition.compare(*example(year=dict(signed_blocked=[2])))["interim"]
    assert "signed" not in match["levels"] and "scope" in match["levels"]
    papers, rows = example()
    rows["annual"][0][3] = amount(-100)
    with pytest.raises(DataQualityError):
        repetition.compare(papers, rows)
    papers["annual"] = item(rows["annual"], "20151231", "20160423")
    assert not repetition.compare(papers, rows)


def test_different_year_or_exchange_code_must_not_match():
    assert not repetition.compare(*example(year=dict(period="20141231")))
    assert not repetition.compare(*example(year=dict(code="000133")))
