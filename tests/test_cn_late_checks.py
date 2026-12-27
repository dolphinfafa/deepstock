"""The later FY2019 statements and the 2010 comparative remain attached to their own release dates."""
from copy import deepcopy

import pytest

from deepstock.data.store import DataQualityError
from scripts import cn_missing_directory as docs
from scripts import report_cn_late_checks as checks
from scripts import report_cn_late_grids as grids


def test_signed_precision_and_column_boundaries_are_exact():
    assert grids.signed("-1,234", "600545") == -123400000
    assert grids.signed("1", "603157") == 100000
    assert grids.signed("1", "601258") == 100
    assert grids.signed("-0.01", "002355") == -1
    for raw, code in [("1.00", "600545"), ("1", "000667"), ("1,23.00", "000923"),
                      ("1.000", "002355"), ("1234.56", "002359"), ("- 2.50", "600671")]:
        with pytest.raises(DataQualityError):
            grids.signed(raw, code)
    row = [(0, [(0, "a"), (100, "-"), (101, "1.00"), (200, "2.00")])]
    assert grids.field(row, 0, 0, 100, 200) == "-1.00"
    with pytest.raises(DataQualityError):
        grids.field(row, 0, 1)


def test_profit_columns_require_consolidated_attribution_and_correct_headings():
    rows = [(0, [(100, "2019\u5e74\u5ea6"), (200, "2018\u5e74\u5ea6")]),
            (1, [(5, "1.\u5f52\u5c5e\u4e8e\u6bcd\u516c\u53f8\u80a1\u4e1c\u7684\u51c0\u5229\u6da6"), (100, "-0.01"), (200, "1.00")])]
    def extract():
        return grids.annual("002355", rows, (0, 1, 1, 100, 200), statement=True)
    assert extract() == (-1, 100)
    rows[0][1][:] = [(100, "2018\u5e74\u5ea6"), (200, "2019\u5e74\u5ea6")]
    with pytest.raises(DataQualityError, match="heading"):
        extract()
    rows[1][1][0] = (5, "1.\u8425\u4e1a\u6536\u5165")
    with pytest.raises(DataQualityError, match="parent"):
        extract()


def test_quarters_cannot_slide_across_columns():
    rows = [(0, [(110, "\u7b2c\u4e00\u5b63\u5ea6"), (210, "\u7b2c\u4e8c\u5b63\u5ea6"), (310, "\u7b2c\u4e09\u5b63\u5ea6"), (410, "\u7b2c\u56db\u5b63\u5ea6")]),
            (1, [(1, grids.SUMMARY), (100, "0.01"), (200, "0.02"), (300, "-0.03"), (400, "0.04")])]
    assert grids.quarter("002355", rows, rows, (0, 1, 1, 100, 200, 300, 400)) == [1, 2, -3, 4]
    with pytest.raises(DataQualityError, match="Shifted"):
        grids.quarter("002355", rows, rows, (0, 1, 1, 100, 110, 300, 400))


def test_disagreement_between_pdf_engines_is_fatal(monkeypatch):
    monkeypatch.setattr(grids, "axes", lambda page: page)
    monkeypatch.setattr(grids, "interpreted", lambda code, tables: (10, tables[0], 11, [1, 2, 3, 4]))
    with pytest.raises(DataQualityError, match="Different physical"):
        grids.physical([dict(pdfium=10, pypdf=11)], "002355")
    row = grids.physical([dict(pdfium=9, pypdf=9)], "002355")
    assert row["annual_difference"] == 1 and row["quarter_difference"] == -1
    paper = dict(code="002355", digest="sha", value=None, status="direct", warnings=["no_shared_column"])
    row.update(code="002355", source="sha")
    original = deepcopy(paper)
    answer = checks.clarify(paper, row, False)
    assert paper == original and answer["warnings"] == ["competing_values", "quarter_warning"]
    with pytest.raises(DataQualityError):
        checks.clarify(dict(paper, value=grids.amount(10)), row, False)
    with pytest.raises(DataQualityError):
        checks.clarify(dict(paper, status="conflict"), row, False)


def test_distinguish_other_companies_and_previous_annual_references():
    pages = ["\u516c\u53f8\u4ee3\u7801:600671\u676d\u5dde\u5929\u76ee\u5c71\u836f\u4e1a\u80a1\u4efd\u6709\u9650\u516c\u53f82019\u5e74\u5e74\u5ea6\u62a5\u544a", "", "", "",
             "\u957f\u57ce\u5f71\u89c6\u80a1\u4efd\u6709\u9650\u516c\u53f8(\u80a1\u7968\u4ee3\u7801:002071)\u957f\u57ce\u56fd\u9645\u52a8\u6f2b\u6e38\u620f\u80a1\u4efd\u6709\u9650\u516c\u53f8(\u80a1\u7968\u4ee3\u7801:000835)",
             "A\u80a1\u4e0a\u6d77\u8bc1\u5238\u4ea4\u6613\u6240\u5929\u76ee\u836f\u4e1a600671ST\u5929\u76ee"]
    assert checks.identity("600671", pages)["context"] == "other_companies"
    pages[0] += " \u516c\u53f8\u4ee3\u7801:002071"
    with pytest.raises(DataQualityError):
        checks.identity("600671", pages)
    pages = ["\u5317\u8baf\u96c6\u56e2\u80a1\u4efd\u6709\u9650\u516c\u53f82019\u5e74\u5e74\u5ea6\u62a5\u544a\u5168\u6587", "\u5bf9\u516c\u53f8\u300a2018\u5e74\u5e74\u5ea6\u62a5\u544a\u300b", "", "", "", "",
             "\u80a1\u7968\u7b80\u79f0*ST\u5317\u8baf\u80a1\u7968\u4ee3\u7801002359"]
    assert checks.identity("002359", pages)["context"] == "previous_report"
    pages[0] += "2018\u5e74\u5e74\u5ea6\u62a5\u544a"
    with pytest.raises(DataQualityError):
        checks.identity("002359", pages)


def test_subsequent_change_cannot_enter_an_earlier_snapshot():
    day, cutoff, later = "20200825", "20200831", "20201125"
    code = "600634.SH"
    info = dict(next_public=cutoff, next_provider=cutoff, selected=[["5", "20191231", day, "a"]],
                provider={day: ["a", "5"]}, full={day: ["first", "unmarked"]})
    entries = {"first": dict(code=code[:6], stamp=day, value="a", label="unmarked", warnings=[])}
    before, after, changed = checks.review(code, info, entries)
    assert before["sole"] and not changed and not after
    for stamp in (cutoff, later):
        data = dict(info, provider={**info["provider"], stamp: ["b", "1"]},
                    full={**info["full"], stamp: ["next", "revised"]})
        other = dict(entries, next=dict(code=code[:6], stamp=stamp, value="b", label="revised", warnings=[]))
        earlier, extra, changed = checks.review(code, data, other)
        assert earlier == before and changed and extra[0]["matched"] and extra[0]["reports_changed"]
    wrong = dict(info, full={"20200826": ["first", "unmarked"]})
    entries["first"]["stamp"] = "20200826"
    earlier, _, _ = checks.review(code, wrong, entries)
    assert earlier["agreement"] and not earlier["exact"] and not earlier["supported"]


def test_comparative_keeps_its_own_publication_and_source():
    for symbol, source in (("601268.SH", "former_comparative"), ("601558.SH", "prior_comparison")):
        code = symbol[:6]
        prior, current, day, cut = "20100930", "20110930", "20111025", "20111230"
        citation = dict(path="report", issued=day, pages=[14])
        data = dict(source=source, code=symbol, published=day, period=prior, citations=[citation])
        origins = {"report": [code, current, day]}
        releases = {(code, current): [[day, "report", "unmarked", 1], [cut, "on-cut", "revised", 1]]}
        def check():
            return docs.document_role(symbol, cut, data, current, releases, origins)
        if code == "601268":
            with pytest.raises(DataQualityError):
                check()
            releases[code, prior] = [["20101022", docs.PAPER, "unmarked", 191]]
        role = check()
        assert role["attributed"] == prior and role["report"] == current and role["same_day"]
        assert role["history"] == ["report"] and role["publication"] == day
        assert role["originals"] == ([docs.PAPER] if code == "601268" else [])
        data["citations"].append(citation)
        with pytest.raises(DataQualityError, match="Duplicate"):
            check()
        data["citations"] = [dict(citation, issued="20101022")]
        with pytest.raises(DataQualityError):
            check()
        data["citations"] = [citation]
        releases[code, prior] = [["20101022", "unregistered", "unmarked", 191]]
        with pytest.raises(DataQualityError):
            check()
