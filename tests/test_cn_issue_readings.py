"""Independent source receipts, issuer corroboration and alternatives preserve the original clock."""
import pytest

from deepstock.data.store import DataQualityError
from scripts import report_cn_issue_readings as audit


def paper():
    return dict(complete=True, pages=15, status="direct", name="a"*64, text="b"*64, source="d"*64,
                native=[[4, "summary_pair", "c"*64, "b"*64, None]], disputes=[False]*3,
                table=dict(status="none", tables={}, original="currency"))


def test_annual_and_other_column_disagree():
    main = paper()
    annual = dict(source=main["source"], complete=True, pages=15, status="direct", name=main["name"],
                  text=main["text"], field=dict(value="c"*64, pages=[12], warnings=[]))
    original = audit.combine(main, annual, "direct")
    assert original["value"] == "c"*64 and original["pages"] == [4, 12]
    annual["field"]["value"] = "e"*64
    result = audit.combine(main, annual, "direct")
    assert result["value"] is None and "dispute" in result["notes"]
    with pytest.raises(DataQualityError):
        audit.combine(main, dict(annual, text="e"*64), "direct")


def test_earlier_identity_requires_strictly_earlier_unmarked_file():
    a, b = "finalpage/2019-04-22/1207000001.PDF", "finalpage/2020-04-22/1207000002.PDF"
    src = {a: paper(), b: dict(paper(), status="name_only", source="e"*64)}
    files = {a: ["600001", "20190331", "20190422", "d"*64], b: ["600001", "20200331", "20200422", "e"*64]}
    labels = {a: "unmarked", b: "unmarked"}
    assert audit.documents(files, labels, src, {})[b]["earlier"] == [a]
    labels[a] = "cancelled"
    assert audit.documents(files, labels, src, {})[b]["identity"] == "name_only"
    with pytest.raises(DataQualityError):
        audit.documents(files, labels, {a: src[a]}, {})


def test_alternative_does_not_backdate():
    row = dict(code="600001.SH", cutoff="20200630")
    term = dict(position="between", period="20200331", stamp="20200625", token="f"*64, releases=[])
    other = dict(code="600001", period="20200331", vendor="20200625", disclosure="20200629",
                 token="f"*64, months=[["20200630", "strict"]], citations=[2], reports=["100"], reason="revised")
    assert audit.substitute(row, term, other)["date"] == "20200629"
    with pytest.raises(DataQualityError):
        audit.substitute(row, term, dict(other, disclosure=row["cutoff"]))
    with pytest.raises(DataQualityError):
        audit.substitute(row, dict(term, position="sole"), other)
