"""Negative controls for earlier fiscal periods and duplicated original references."""
import pytest

from deepstock.data.store import DataQualityError
from scripts import cn_preceding_fields as fields
from scripts import report_cn_preceding_evidence as evidence

TOKEN = "f" * 64
CODE = "000001.SZ"
PATH = "finalpage/2019-04-10/111.PDF"


def example():
    parts = {"current": ["20181231", "20190410", TOKEN, "sole", [PATH]]}
    record = [CODE, "20190430", "advanced_period", TOKEN, "all_sole", parts]
    check = dict(code=CODE, cutoff="20190430", history="advanced_period", state=TOKEN, difference="opposite",
                 periods=["20181231", "20190331"], dates=["20190410", "20190425"], warning=None)
    papers = {PATH: dict(code="000001", stamp="20190410", period="20181231", label="unmarked",
                        value=TOKEN, pages=[1, 4], warnings=[], status="direct")}
    return record, check, papers


def test_exact_earlier_amount_is_not_enough_without_identity_and_dated_versions():
    old, check, papers = example()
    good = fields.earlier_month(old, check, papers, {})
    assert good["exact"] and good["unmarked_repeated"] and good["paired_history"] == "opposite"
    other = fields.earlier_month(old, dict(check, warning="different"), papers, {})
    assert other["exact"] and not other["unmarked"]
    for day, expected in (("20190429", True), ("20190430", False), ("20190501", False)):
        result = fields.earlier_month(old, check, papers, {("000001", "20181231"): [day]})
        assert result["notice"] is expected and result["unmarked"] is not expected
    for updates in (dict(status="name_only"), dict(value="e" * 64), dict(warnings=["quarter_warning"])):
        result = fields.earlier_month(old, check, {PATH: dict(papers[PATH], **updates)}, {})
        assert not result["exact"] and not result["unmarked"]


def test_missing_previous_terms_stay_missing_even_with_a_valid_current_column():
    old, check, papers = example()
    path = "finalpage/2010-10-15/123.PDF"
    period = "20100930"
    check.update(periods=[period, "20110331"], dates=["20101015", "20110415"], history="new_period_addition")
    parts = dict(current=[period, "20101015", TOKEN, "sole", [path]],
                 annual=["20091231", "20100415", TOKEN, "outside", []],
                 interim=["20090930", None, None, "missing_value", []])
    old[2:] = ["new_period_addition", TOKEN, "missing_value", parts]
    papers = {path: dict(papers[PATH], stamp="20101015", period=period)}
    out = fields.earlier_month(old, check, papers, {})
    assert not out["exact"] and not out["first"] and out["roles"]["current"]["exact"]["status"] == "same"
    assert out["roles"]["annual"]["exact"]["status"] == "outside"
    parts["annual"][-1].append(PATH)
    with pytest.raises(DataQualityError, match="borrowed"):
        fields.earlier_month(old, check, papers, {})
    del parts["annual"]
    with pytest.raises(DataQualityError, match="term"):
        fields.earlier_month(old, check, papers, {})


def test_a_common_term_can_be_subtracted_later_without_any_restatement():
    first = ["current", "20170331", "20170410", TOKEN]
    second = ["interim", *first[1:]]
    same, = fields.overlap([first], [second])
    assert same["opposite_weight"] and same["state"] == "same"
    assert fields.overlap([first], [["annual", "20171231", "20180315", TOKEN]]) == []
    for new, state in ((TOKEN, "later_equal"), ("d" * 64, "later_different")):
        report = [*second[:2], "20180415", new]
        assert fields.overlap([first], [report])[0]["state"] == state
    with pytest.raises(DataQualityError, match="one disclosure"):
        fields.overlap([first], [[*second[:3], "d" * 64]])
    with pytest.raises(DataQualityError, match="reversed"):
        fields.overlap([first], [[*second[:2], "20170408", TOKEN]])


def test_paired_counts_preserve_the_unchanged_side():
    before = [dict(version=TOKEN, cutoff="20200430", unmarked=[False, True])]
    after = [dict(before[0], unmarked=[True, True])]
    assert evidence.change(before, after)["both"] == {"gain": 1, "loss": 0}
    with pytest.raises(DataQualityError):
        evidence.change(before, [dict(before[0], unmarked=[True, False])])
