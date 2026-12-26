"""Keep component identity and arithmetic checks separate from the physical-column extension."""
from copy import deepcopy

import pytest

from deepstock.data.store import DataQualityError
from scripts.report_cn_component_geometry import comparison, evaluate, previous_case
from scripts.report_cn_correction_evidence import amount


def fixture():
    inputs = [("annual", "20161231", "20170331", 680001),
              ("interim", "20160331", "20160420", -275001),
              ("current", "20170331", "20170422", -842200)]
    row = dict(c="000001.SZ", cut="20170428", issues=["one_column"], complete=False, parts={},
               signed=amount(-842200 + 680001 + 275001))
    checks, values, names, boxes, annual = {}, {}, {}, {}, {}
    for role, period, stamp, val in inputs:
        path = "finalpage/" + stamp[:4] + "-" + stamp[4:6] + "-" + stamp[6:] + "/file.PDF"
        grade = "verified_register" if role == "annual" else "one_column" if role == "current" else "two_columns"
        row["parts"][role] = dict(period=period, evidence=grade, stamp=stamp, token=amount(val),
                                  releases=[[stamp, "unmarked", grade, path]])
        checks[path] = dict(token=amount(val), period=period, code="000001", digest="pdf", found=[[2, [3]], [5, [7]]])
        values[path] = val
        names[path] = dict(identifier="label", caption="exact", code="000001", organization="org",
                           company="name", day=stamp, period=period, status="unmarked")
        if role == "annual":
            checks[path].update(corroborated=[2], original=[2, 4])
            box = dict(page=4, grade="matches", cells=[dict(token=amount(val))])
            annual[path] = dict(tested=True, checks=[box], digest="pdf", code="000001")
        else:
            boxes[path] = dict(grade=grade, digest="pdf", checked="dual", raw=[2, 5],
                               supported=[2, 5], named=[2, 5], contrary=False)
    return row, checks, values, names, {}, boxes, annual


def test_physical_annual_cell_is_a_separate_diagnostic():
    data = fixture()
    copy = deepcopy(data)
    result = evaluate(*data)
    assert result["arithmetic"] and result["columns"] and result["register"] == 1
    assert result["raw"] == "insufficient_common_pages" and result["augmented"] == "direct"
    assert data == copy
    enriched = dict(result, **previous_case(result, {}))
    assert comparison([enriched], "raw")["added"] == 0
    assert comparison([enriched], "augmented")["strong_added"] == 1
    annual = next(iter(data[-1].values()))["checks"][0]
    annual["grade"] = "rounded"
    assert evaluate(*data)["augmented"] == "insufficient_common_pages"
    annual["grade"] = "differs"
    with pytest.raises(DataQualityError):
        evaluate(*data)


def test_annual_support_cannot_resolve_a_dispute_or_cover_failure():
    data = fixture()
    box = next(iter(data[-2].values()))
    box.update(checked="conflict", contrary=True)
    assert evaluate(*data)["augmented"] == "conflict"
    box.update(checked="dual")
    with pytest.raises(DataQualityError):
        evaluate(*data)
    box.update(contrary=False)
    name = next(iter(data[3].values()))
    name["caption"] = "multiple"
    assert evaluate(*data)["augmented"] == "unresolved"
    name.update(caption="exact")
    box["checked"] = "label"
    assert evaluate(*data)["augmented"] == "direct" and not evaluate(*data)["columns"]


def test_missing_raw_numbers_and_offsets():
    data = fixture()
    paths = list(data[2])
    data[2][paths[0]] += 1
    data[2][paths[1]] += 1
    with pytest.raises(DataQualityError, match="individual term"):
        evaluate(*data)
    data = fixture()
    data[2][paths[1]] = None
    data[1][paths[1]]["found"] = []
    data[-2][paths[1]].update(raw=[], supported=[], checked="insufficient")
    answer = evaluate(*data)
    assert not answer["arithmetic"] and answer["raw"] == answer["augmented"] == "arithmetic"


@pytest.mark.parametrize("field", ["title", "stamp", "period", "code", "digest", "result", "raw", "counterpart"])
def test_fail_closed_on_changed_components(field):
    data = fixture()
    row, checks, values, names, index, boxes, annual = data
    part = row["parts"]["current"]
    path = part["releases"][0][3]
    if field == "title":
        part["releases"][0][1] = "cancelled"
    if field == "stamp":
        row["cut"] = part["stamp"]
    if field == "period":
        row["parts"]["interim"]["period"] = "20160930"
    if field == "code":
        checks[path]["code"] = "000002"
    if field == "digest":
        boxes[path]["digest"] = "other"
    if field == "result":
        row["signed"] = amount(112803)
    if field == "raw":
        boxes[path]["raw"] = [2]
    if field == "counterpart":
        del row["parts"]["annual"]
    with pytest.raises(DataQualityError):
        evaluate(*data)
