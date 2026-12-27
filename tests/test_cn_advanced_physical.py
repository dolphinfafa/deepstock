"""No cross-page agreement and no hidden quarterly overrides in the physical register."""
from copy import deepcopy

import pytest

from deepstock.data.store import DataQualityError
from scripts import report_cn_advanced_physical as audit
from scripts.report_cn_correction_evidence import amount


def inputs():
    paper = dict(code="000001", period="20171231", stamp="20180420", digest="file", label="unmarked",
                 status="direct", warnings=["no_shared_column"], pages=[], layouts=[], value=None)
    row = dict(common=[], complete=True, pages=10, pdfium=dict(cells=[]), pypdf=dict(cells=[]))
    first, old = amount(-551215), amount(2102200)
    item = dict(source="file", period="20171231", code="000001", control=False,
                readers={engine: [[3, 17, "annual_three", first, old]] for engine in ("pdfium", "pypdf")},
                common=[[3, "annual_three", first, old]], conflict=False, prior_conflict=False)
    return paper, row, item


def test_same_page_and_exact_amount_required_for_additional_evidence():
    paper, row, item = inputs()
    after = audit.corroborate(paper, row, item)
    assert after["value"] == amount(-551215) and after["pages"] == [3] and not after["warnings"]
    assert not paper["value"] and paper["warnings"] == ["no_shared_column"]
    item["readers"]["pypdf"][0][0] = 4
    with pytest.raises(DataQualityError):
        audit.corroborate(paper, row, item)
    item["common"] = []
    assert audit.corroborate(paper, row, item) == paper


def test_newly_read_annual_must_check_quarters_and_unshared_cells():
    paper, row, item = inputs()
    row["quarters"] = [[4, amount(10)]]
    assert audit.corroborate(paper, row, item)["warnings"] == ["quarter_warning"]
    row["quarters"][0][-1] = amount(-551215)
    assert not audit.corroborate(paper, row, item)["warnings"]
    row["competing"] = True
    assert audit.corroborate(paper, row, item)["warnings"] == ["quarter_warning"]
    item["readers"]["pdfium"].append([5, 23, "dated_consolidated", amount(403010), amount(2102200)])
    with pytest.raises(DataQualityError):
        audit.corroborate(paper, row, item)
    item["conflict"] = True
    changed = audit.corroborate(paper, row, item)
    assert "competing_values" in changed["warnings"] and not changed["value"]


def test_original_pages_and_comparative_disagreements_remain():
    paper, row, item = inputs()
    first = amount(-551215)
    paper.update(value=first, pages=[9], layouts=["statement"], warnings=["quarter_warning"])
    row["common"] = [[9, "statement", first]]
    row["pdfium"]["cells"] = [[9, 22, "statement", first]]
    item["control"] = True
    saved = deepcopy(paper)
    after = audit.corroborate(paper, row, item)
    assert after["pages"] == [3, 9] and after["warnings"] == paper["warnings"] and paper == saved
    item["readers"]["pypdf"].append([6, 1, "annual_three", first, amount(-550120)])
    item["prior_conflict"] = True
    assert audit.corroborate(paper, row, item)["warnings"] == ["competing_values", "quarter_warning"]
    with pytest.raises(DataQualityError):
        audit.corroborate(paper, row, dict(item, source="changed"))
