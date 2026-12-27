"""Two independent printed statements and their quarterly arithmetic remain separate."""
import pytest

from deepstock.data.store import DataQualityError
from scripts import cn_issue_annuals as audit


def paper(ending="d"):
    cell = [6, 12, "summary", "d"*64]
    return dict(period="20191231", source="a"*64, proof="b"*64, status="direct", name="issuer",
                pages=52, complete=True, checked_sum=True, balanced=ending == "d",
                quarters=[[8, *["b"*64]*4, ending*64]], conflict=[False], competing=False,
                pdfium=dict(cells=[cell]), pypdf=dict(cells=[cell]), common=[[6, *cell[2:]]])


def test_year_and_quarter_total_disagree_without_changing_year():
    balanced = audit.evidence(paper())
    different = audit.evidence(paper("e"))
    assert balanced["field"]["value"] == different["field"]["value"] == "d"*64
    assert not balanced["field"]["warnings"] and different["field"]["warnings"] == ["quarter_warning"]
    assert not different["balanced"] and different["compared"]
    with pytest.raises(DataQualityError):
        audit.evidence(dict(paper("e"), balanced=True))


def test_unshared_opposing_reading_retained():
    item = paper()
    item["pypdf"]["cells"] = [[6, 12, "summary", "d"*64], [24, 2, "statement", "e"*64]]
    with pytest.raises(DataQualityError):
        audit.evidence(item)
    item.update(conflict=[True], checked_sum=False, balanced=False)
    assert audit.evidence(item)["field"]["warnings"] == ["competing_values"]


def test_nonannual_or_later_assignment_rejected():
    path = "finalpage/2020-04-28/1207000000.PDF"
    claim = ["600005", "20191231", "20200428", "a"*64]
    audit.validate(path, claim)
    with pytest.raises(DataQualityError):
        audit.validate(path, [claim[0], "20190930", *claim[2:]])
    with pytest.raises(DataQualityError):
        audit.validate(path.replace("04-28", "11-30"), [*claim[:2], "20201130", claim[-1]])
