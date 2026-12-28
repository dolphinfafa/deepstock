"""Additional public dates never reuse a previously requested half-year."""
import pytest

from deepstock.data.store import DataQualityError


from scripts.cn_monthly_third_series import QUEUES, chunk, counts, first, folder, jobs, pin


@pytest.mark.parametrize("stage,pages,halves", [(1, 1, 1), (2, 2, 4), (3, 3, 11)])
def test_bounded_request_list(stage, pages, halves, tmp_path):
    rows = jobs(stage)
    assert pin(rows) == QUEUES[stage] and rows == jobs(3)[:pages+halves]
    assert sum(row[3] == "label" for row in rows) == pages
    assert len({folder(tmp_path, row) for row in rows}) == len(rows)
    assert not {r[-1] for r in rows} & {r[-1] for r in first(3)}
    assert all(r[-1].startswith("https://q.stock.sohu.com/") for r in rows)


@pytest.mark.parametrize("stage", ["1", 0, 4, False, 3.0])
def test_stage_type_and_scope(stage):
    with pytest.raises(DataQualityError):
        jobs(stage)


def test_old_response_path_and_unknown_dates_refused(tmp_path):
    with pytest.raises(DataQualityError):
        folder(tmp_path, first(3)[-1])
    with pytest.raises(DataQualityError):
        folder(tmp_path, ["002564", "20150101", "20151231", "daily", "modified"])


def test_markers_keep_receipt_header_and_historical_code():
    label, request = jobs(1)
    actual = chunk(request, "version", "heading", {"20130104": {}})
    assert actual["code"] == "002357" and actual["source"] == "version" and actual["heading"] == "heading"
    for args in ((label, "a", "b", {"20130104": {}}), (request, "", "b", {"20130104": {}}),
                 (request, "a", "b", {}), (request, "a", "b", {"20130701": {}})):
        with pytest.raises(DataQualityError):
            chunk(*args)


def test_stage_counts_exclude_earlier_response():
    meta = dict(code="A", positive=2, measured=1, zero=1)
    result = counts(dict(sources=["a", "b", "c"], records=[meta, meta]))
    assert result["fresh"] == 3 and result["positive"] == 4 and result["groups"] == {"A": 4}
    assert result["measured"] == result["zero"] == 2
