"""Second native readings must retain dates, signs, physical pages and separate arithmetic."""
from copy import deepcopy

import pytest

from deepstock.data.store import DataQualityError
from scripts import cn_native_components as inputs
from scripts import report_cn_native_components as n


@pytest.mark.parametrize("bad", [
    "(7,650.00)", "1,000.123", "+1,234.55", "12.50%", "6,701.29 %", "\uff0d 6,701.29", "\u2212\n6,701.29",
    "3,521.31 \u4e07\u5143", "5,525.00\u5143/\u80a1", "5,300.60\u7f8e\u5143", "11,012.00)", "--7128.90", "( 2,100.56", "4,625.\n91",
])
def test_ambiguous_tokens(bad):
    assert list(n.figures(bad)) == []


def test_signed_amount_precedes_comparison_and_label_is_separate():
    text = "\u5f52\u5c5e\u4e8e\u4e0a\u5e02\u516c\u53f8\u80a1\u4e1c\u7684\u51c0\u5229\u6da6\uff08\u5143\uff09 \u22127,198.80 \n 6,735.25"
    a, b = list(n.figures(text))
    assert (a[0], a[2:]) == (-719880, (True, True))
    assert (b[0], b[2]) == (673525, False)
    assert list(n.figures("\u6263\u9664\u540e\u5f52\u5c5e\u4e8e\u6bcd\u516c\u53f8\u80a1\u4e1c\u7684\u51c0\u5229\u6da6 1,010.00"))[0][2] is False


def test_different_pages_do_not_establish_a_common_print():
    spec = dict(prior=[1, 3], named=[1, 3], period="20170930", code="000123", token=n.amount(765012),
                entire=False, digest="a")
    assert inputs.pages(spec, 4) == [1, 2, 3]
    assert inputs.pages(dict(spec, entire=True), 4) == [1, 2, 3, 4]
    with pytest.raises(DataQualityError):
        inputs.pages(dict(spec, entire=True), 2)
    a = dict(total=4, issues={}, pages={"1": "7,650.12", "2": "", "3": ""})
    b = dict(total=4, issues={}, pages={"1": "", "2": "", "3": "7650.12"})
    same, value = n.reconcile(spec, dict(pdfium=a, pypdf=b), "x")
    assert (same["common"], value) == ([], None)
    b["pages"]["1"] = a["pages"]["1"]
    a["pages"]["2"] = b["pages"]["2"] = "7,650.12"
    same, value = n.reconcile(spec, dict(pdfium=a, pypdf=b), "x")
    assert value == 765012 and same["common"] == [1, 2] and same["cited"] == [1]
    assert not same["unit_near"] and not same["adjacent"]


def fixture():
    row = dict(c="000123.SZ", cut="20180731", parts={}, signed=n.amount(-400))
    earlier = dict(sources={})
    prior = dict(primary="direct", annual="direct", columns=True)
    outputs, values = {}, {}
    for role, period, day, value in [("current", "20180630", "2018-07-24", -3220),
                                      ("annual", "20171231", "2018-04-12", 5430),
                                      ("interim", "20170630", "2017-07-19", 2610)]:
        path = "finalpage/" + day + "/report.PDF"
        stamp = day.replace("-", "")
        row["parts"][role] = dict(period=period, stamp=stamp, releases=[[stamp, "unmarked", "grade", path]],
                                  evidence="grade", token=n.amount(value))
        earlier["sources"][role] = dict(path=path)
        values[path] = value
        outputs[path] = dict(complete=True, contrary=False, common=[1, 2], cited=[1, 2], named=[1, 2],
                             adjacent=[], unit_near=[])
    return row, earlier, prior, outputs, values


def test_no_offsetting_error_or_same_day():
    args = fixture()
    result = n.triple(*args)
    assert result["complete"] and result["cited"] == 2
    row, earlier, _, _, values = deepcopy(args)
    row["cut"] = "20180724"
    with pytest.raises(DataQualityError):
        n.triple(row, *args[1:])
    for role in ("annual", "interim"):
        values[earlier["sources"][role]["path"]] += 1
    with pytest.raises(DataQualityError):
        n.triple(*args[:-1], values)
    values = args[-1].copy()
    values[earlier["sources"]["annual"]["path"]] = None
    assert not n.triple(*args[:-1], values)["complete"]


def test_coverage_does_not_override_original_conflicts():
    row, earlier, prior, outputs, values = fixture()
    prior.update(primary="conflict", annual="conflict")
    result = n.triple(row, earlier, prior, outputs, values)
    assert result["complete"] and result["original"] == result["annual"] == "conflict"
