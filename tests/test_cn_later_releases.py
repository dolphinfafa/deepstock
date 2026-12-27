"""C1 revision clocks, signed cells and older witness controls."""
import pytest

from deepstock.data.store import DataQualityError
from scripts.report_cn_later_releases import chosen, find_row, totals, yearly


def make():
    stable = dict(match="same", last="same")
    change = dict(match="same", last="different", added=True, series=["a", "b"], exact=["a"],
                  period="20181231", publication="20190331", days=["20190331", "20190401"])
    return dict(code="000001.SZ", cutoff="20190430", category="other", normal=True,
                terms=dict(annual=change, current=stable.copy(), interim=stable.copy()))


def test_revision_requires_a_known_source_and_strictly_earlier_date():
    case, = chosen([make()])
    stats = totals([case], {"a": {"current": "x"}, "b": {"current": "y"}})
    assert stats["normal"] == stats["changes"]["annual"] == 1
    with pytest.raises(DataQualityError, match="effect"):
        totals([case], {"a": {"current": "x"}, "b": {"current": "x"}})
    for values in (dict(added=False), dict(days=["20190331", "20190430"]),
                   dict(exact=["a", "b"]), dict(series=["a", "b", "c"])):
        x = make()
        x["terms"]["annual"].update(values)
        with pytest.raises(DataQualityError, match="clock"):
            chosen([x])


def test_incomplete_is_not_a_second_different_amount():
    x = make()
    x["terms"]["annual"]["last"] = "incomplete"
    cases = chosen([x])
    stats = totals(cases, {k: {"current": "same"} for k in ("a", "b")})
    assert stats["cases"] == {"unchanged": 1} and stats["normal"] == 0
    x["terms"]["interim"]["match"] = "tie_same"
    with pytest.raises(DataQualityError):
        chosen([x])


def test_label_must_be_complete_and_unique():
    row = "\u5f52\u5c5e\u4e8e\u4e0a\u5e02\u516c\u53f8\u80a1\u4e1c\u7684\n\u51c0\u5229\u6da6 -1,220.00 3,000.09"
    label = "\u5f52\u5c5e\u4e8e\u4e0a\u5e02\u516c\u53f8\u80a1\u4e1c\u7684\u51c0\u5229\u6da6"
    assert find_row(row, label, 2) == [-122000, 300009]
    for line in ("\u6263\u9664" + row, row + "\n" + row, row.replace("-1", "- 1"), row.replace("-1", "(1")):
        with pytest.raises(DataQualityError):
            find_row(line, label, 2)


def test_check_original_annual_statement_location(monkeypatch):
    data = dict(source="file", pages={"a": [], "b": []})
    original = dict(amount="token", proof="p", basis="paired_tables", pages=[2, 9])
    reading = dict(issuer="000001", period="20201231", day="20210324")
    output = dict(complete=True, conflict=[False], common=[[9, "statement", "token"]], status="direct")
    monkeypatch.setattr("scripts.report_cn_later_releases.document", lambda *args: output)
    assert yearly(data, "token", original, reading)["pages"] == [2, 9]
    for bad in (dict(pages=[2, 10]), dict(amount="another"), dict(basis="summary")):
        with pytest.raises(DataQualityError):
            yearly(data, "token", dict(original, **bad), reading)
