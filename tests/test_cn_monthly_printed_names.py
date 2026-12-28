import pytest

from deepstock.data.store import DataQualityError


from scripts.report_cn_monthly_printed_names import compare, evidence, mark, pin, printed_names, reading


def test_bounded_name_with_independent_code_date_and_title():
    page = "\u9996\u6b21\u516c\u5f00\u53d1\u884c\u80a1\u7968\u4e0a\u5e02\u516c\u544a\u4e66\n\u80a1\u7968\u7b80\u79f0\uff1a\u793a\u4f8b\u80a1\u4efd\n\u80a1\u7968\u4ee3\u7801\uff1a002111\n\u4e0a\u5e02\u65e5\u671f\uff1a2015\u5e743\u670810\u65e5"
    row = dict(evidence([page]), errors=[])
    assert row["names"] == [[1, pin("\u793a\u4f8b\u80a1\u4efd")]]
    result = compare({"pdfium": row, "pypdf": row}, "002111", "20150310")
    assert result["confirmed"] and not result["missing"]
    assert not compare({"pdfium": row, "pypdf": row}, "002112", "20150310")["confirmed"]


def test_no_selection_of_later_security_name():
    names = printed_names("\u80a1\u7968\u7b80\u79f0\u4e3a\u201c*ST\u793a\u4f8b\u201d,\u80a1\u7968\u4ee3\u7801\uff1a600012\n\u80a1\u7968\u7b80\u79f0\uff1a\u53e6\u4e00\u4e2a")
    assert names == ["*ST\u793a\u4f8b", "\u53e6\u4e00\u4e2a"]
    assert printed_names("\u516c\u53f8\u7b80\u79f0\uff1a\u793a\u4f8b") == []


def test_unreadable_documents_remain_incomplete():
    row = dict(evidence([]), errors=[[0, "Error"]])
    result = compare({"pdfium": row, "pypdf": row}, "600002", "20150911")
    assert set(result["missing"]) == {"name", "code", "date", "title", "reading"}


@pytest.mark.parametrize("values,state", [([], "absent"), (["x"], "different"), (["x", "a"], "mixed")])
def test_mixed_or_absent_values(values, state):
    assert mark(set(values), "a") == state


def test_never_extract_an_unverified_copy(tmp_path):
    file = tmp_path/"a.pdf"
    file.write_bytes(b"wrong")
    with pytest.raises(DataQualityError):
        reading(file, "missing", tmp_path, create=True)
