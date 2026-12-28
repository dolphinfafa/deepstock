import pytest

from deepstock.data.store import DataQualityError

from scripts import report_cn_monthly_status_press as study


def media(**edits):
    r = dict(day="20180703", kind="article", clock="09:29", published="20180703", source="https://example.org")
    r.update(edits)
    return r


@pytest.mark.parametrize("start,before", [("09:29", True), ("09:29:59", True), ("09:30", False), ("09:30:00", False)])
def test_end_of_printed_precision(start, before):
    result = study.bounds(media(clock=start), "20180629")
    assert result["before_open"] is before and not result["earlier_cutoff"]


def test_roundup_without_a_line_level_timestamp():
    result = study.bounds(media(kind="roundup", clock="07:46"), "20180629")
    assert result["scope"] == "day" and not result["before_open"]
    prior = study.bounds(media(kind="roundup", clock="17:19", published="20180702"), "20180629")
    assert prior["before_open"] and prior["prior_day"] and not prior["earlier_cutoff"]
    missing = study.bounds(media(kind="unresolved", clock="", published="", source=""), "20180629")
    assert not missing["before_open"]


@pytest.mark.parametrize("edit", [dict(kind="unresolved"), dict(kind="other"), dict(published="20180704"),
                                  dict(clock="9:15"), dict(source="")])
def test_no_inferred_timestamp(edit):
    with pytest.raises(DataQualityError):
        study.bounds(media(**edit), "20180629")


def test_no_single_reader_or_shifted_page():
    code = "000021.SZ"
    p, clause = study.CLAUSES[code]
    assert p == 2
    contents = ["000021", clause]
    assert study.reading(code, dict(pdfium=contents, pypdf=contents))["page"] == 2
    with pytest.raises(DataQualityError):
        study.reading(code, dict(pdfium=contents, pypdf=[clause, "000021"]))


def test_press_ledger_and_source_drift():
    raw = study.TABLE.read_bytes().replace(b"\r\n", b"\n")
    rows = study.references(raw)
    assert len(rows) == 10 and study.references(raw.replace(b"\n", b"\r\n")) == rows
    with pytest.raises(DataQualityError):
        study.references(raw.replace(b"18:36", b"08:36"))
