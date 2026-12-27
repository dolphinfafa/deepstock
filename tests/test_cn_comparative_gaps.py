"""Regression tests for title alternatives, missing uses, dates and held image evidence."""
import gzip
import json

import pytest

from deepstock.data.store import DataQualityError
from scripts import capture_cn_comparative_supplement as collect
from scripts import cn_comparative_gaps as gaps
from scripts import report_cn_comparative_large as image
from scripts.capture_cn_advanced_documents import validate_manifest


def test_absent_report_before_listing_is_not_backfilled():
    def at(first):
        return gaps.timing(first, "601577.SH", "20180630", "20181012", "20190930", "absent", [])
    assert at("20181013")["listing"] == "pre_listing_report"
    assert at("20181012")["listing"] == "pre_listing_period"
    assert at("20180630")["listing"] == "post_listing"
    with pytest.raises(DataQualityError):
        at("20191001")


def test_inexact_dates_cannot_cross_month_or_use_wrong_symbol():
    def check(state, dates, code="000022"):
        rows = [[code, "20170930", d, "unmarked", 10] for d in dates]
        return gaps.timing("19930101", "001872.SZ", "20170930", "20180504", "20180531", state, rows)
    assert check("between", ["20180430", "20180507"])["public_lags"] == [4, -3]
    assert check("before", ["20180425"])["nearest"] == 9
    assert check("after", ["20180530"])["public_lags"] == [-26]
    for wrong in (["20180531"], ["20180504"], ["20170525"], ["20180507", "20180430"]):
        with pytest.raises(DataQualityError):
            check("after", wrong)
    with pytest.raises(DataQualityError):
        check("before", ["20180430"], "001872")
    with pytest.raises(DataQualityError):
        check("before", ["20180505"])


def test_alternate_title_can_only_fill_its_own_gap():
    path = next(iter(gaps.ADDITIONS))
    period, symbol, _ = gaps.ADDITIONS[path]
    stamp = path[10:20].replace("-", "")
    code = symbol + ".SZ"
    starts = {code: "20010401"}
    def sample(state, group, paths, digest="a"):
        active = {"interim": [period, stamp, digest, state, paths]}
        row = [code, "20120731", "pair", group, active]
        return dict(records=[row], titles={path: [symbol, period, stamp, "unmarked", 226]})
    old = sample("absent", "absent", [])
    proposed = sample("sole", "no_exact", [path])
    claims, changed = gaps.relevant(old, proposed, starts)
    assert len(changed) == 1 and claims[0]["conditional"] == [path] and not claims[0]["original"]
    assert not old["records"][0][-1]["interim"][4]
    with pytest.raises(DataQualityError):
        gaps.relevant(old, sample("sole", "no_exact", [path], "b"), starts)
    with pytest.raises(DataQualityError):
        gaps.relevant(sample("before", "no_exact", ["other"]), proposed, starts)
    with pytest.raises(DataQualityError):
        gaps.relevant(old, sample("sole", "all_sole", ["unknown"]), starts)


def test_guarded_supplement_needs_both_complete_original_scopes(tmp_path):
    validate_manifest(gaps.ADDITIONS, gaps.PLAN)
    assert collect.budget(gaps.ADDITIONS, {}) == 24 * 2**20
    with pytest.raises(DataQualityError):
        collect.budget(dict(extra=[]), {})
    with pytest.raises(DataQualityError, match="completed"):
        collect.prerequisite(tmp_path)
    root = tmp_path / collect.ROOT
    root.mkdir()
    (root / "refused.json").write_text("{}")
    with pytest.raises(DataQualityError, match="refused"):
        collect.prerequisite(tmp_path)
    with pytest.raises(DataQualityError):
        collect.report(tmp_path, fetch=True, cache=tmp_path)


def test_thousand_yuan_display_never_supplies_exact_cents():
    assert image.displayed_thousands("1,233") == 123300000
    assert image.rounding(123349999) == 123300000
    assert image.rounding(-123350000) == -123400000
    with pytest.raises(DataQualityError):
        image.displayed_thousands("1,233.00")


def reading(text, n, size=2.2):
    lines = [[[22, 44, 50, 7, text]]]
    return dict(lines=lines, proof=image.pin(lines), source="sample", scale=size, page=n)


def test_discovery_never_repairs_a_digit_or_joins_candidate_ocr_lines():
    row = reading("-1,101.00", 3)
    assert image.position(row, 10, 20) == image.amount(-110100)
    assert not image.position(row, 20, 20)
    assert not image.position(reading("-1,10I.00", 3), 10, 20)
    row["lines"] *= 2
    assert not image.position(row, 10, 20)
    assert image.select_pages([reading(image.WORDS[3], 3), reading(image.WORDS[3], 118)]) == [1, 3, 4, 118]


def test_wrong_scan_page_fails_and_does_not_invoke_an_engine(tmp_path):
    row = reading("unreadable", 7)
    folder = tmp_path / "sample"
    folder.mkdir()
    path = folder / "7-2.2.json.gz"
    path.write_bytes(gzip.compress(json.dumps(row).encode()))
    assert image.observed(tmp_path, "sample", 7, 2.2) == row
    for wrong in (dict(row, page=17), dict(row, lines=[]), dict(row, scale=3.4), dict(row, source="other")):
        path.write_bytes(gzip.compress(json.dumps(wrong).encode()))
        with pytest.raises(DataQualityError):
            image.observed(tmp_path, "sample", 7, 2.2)
