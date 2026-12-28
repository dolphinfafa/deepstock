import pytest

from deepstock.data.store import DataQualityError

from scripts import cn_monthly_halt_continuations as records


def test_merge_overlapping_dates_only_for_same_issuer():
    keys = [("002070", "20120803"), ("002070", "20120801"), ("000594", "20120801"), ("002070", "20120601")]
    assert records.spans(keys, {"002070": "a", "000594": "b"}) == [
        ["000594", "b", "20120729", "20120803"], ["002070", "a", "20120529", "20120603"],
        ["002070", "a", "20120729", "20120805"]]


@pytest.mark.parametrize("issuer,day,end", [
    ("000033", "20121205", "20121221"), ("600086", "20130401", "20130410"),
    ("002260", "20130401", "20130425"), ("002089", "20130806", "20130814"),
])
def test_follow_through_resumption(issuer, day, end):
    assert records.spans([(issuer, day)], {issuer: "d"})[0][-1] == end


def test_only_named_development_keys():
    for key in (("x", "20120803"), ("y", "20201230")):
        with pytest.raises(DataQualityError):
            records.spans([key], {"y": "b"})


def test_must_check_original_hash_before_fetch_or_save(tmp_path):
    with pytest.raises(DataQualityError):
        records.acquire(tmp_path, [], records.PLAN)
    with pytest.raises(DataQualityError):
        records.receipts(tmp_path, {})
    with pytest.raises(DataQualityError):
        records.subset({})
    assert not list(tmp_path.iterdir())


def test_names_cover_separate_sets():
    assert len(records.NAMES) == 42 and len(records.NEW) == 15
    assert records.NEW < records.NAMES and len(records.NAMES-records.NEW) == 27
