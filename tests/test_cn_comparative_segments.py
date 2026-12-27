"""Segment boundaries, replay identity, error accounting and mandatory coverage."""
from copy import deepcopy

import pytest

from deepstock.data.store import DataQualityError
from scripts import report_cn_comparative_segments as audit


def schedule(n=3):
    return {str(i).zfill(5): ["20160331", "000028", 512] for i in reversed(range(n))}


def read(group):
    entries, ledger = {}, {}
    for path, (period, code, _) in group.items():
        version = audit.pin(path)
        entries[path] = dict(source=version, period=period, code=code, proof=audit.pin(version), pages=1,
                             common=[], physical=None, complete=False, errors={"pypdf": [[1, "UnpairedSurrogate"]]})
        ledger[path] = [version, "2026-12-26T12:00:00+00:00", 1024]
    return dict(ledger=ledger, records=entries, secondary={}, host="quantitative", source=audit.pin(group),
                texts=audit.pin({p: v["proof"] for p, v in entries.items()}), versions=audit.VERSIONS,
                strategy_input_approved=False, holdout_locked=True, returns_examined=False)


def test_only_the_last_block_may_have_fewer_than_256():
    chunks = list(audit.pieces(schedule(11032), 0, 11032))
    assert len(chunks) == 44 and len(chunks[-1][1]) == 24
    assert [k for _, part in chunks for k in part] == sorted(schedule(11032))
    assert [i for i, _ in chunks] == list(range(0, 11032, 256))


@pytest.mark.parametrize("lo, hi", [(0, 0), (12, 1000), (0, 511), (0, 1001), (768, 256)])
def test_incomplete_or_impossible_boundary(lo, hi):
    with pytest.raises(DataQualityError):
        list(audit.pieces(schedule(1000), lo, hi))


def test_full_check_retains_incomplete_pages(tmp_path):
    group = schedule(259)
    for first, part in audit.pieces(group, 0, len(group)):
        audit.persist(tmp_path / (str(first) + "-" + audit.pin(part)), read(part))
    prefix = audit.verify(tmp_path, group, stop=256)
    assert not prefix["compared_to_full"] and prefix["count"] == 256
    result = audit.verify(tmp_path, group, read(group))
    assert result["compared_to_full"] and len(result["segments"]) == 2
    assert result["count"] == len(result["errors"]) == result["pages"] == 259
    assert not result["provider_values_used"] and not result["outcomes_examined"]
    with pytest.raises(DataQualityError):
        audit.verify(tmp_path, group, read(group), stop=256)


@pytest.mark.parametrize("field", ["ledger", "secondary", "records"])
def test_replay_compares_every_receipt_including_negative_results(field):
    group = schedule()
    before = read(group)
    after = deepcopy(before)
    after[field]["00000"] = "changed"
    with pytest.raises(DataQualityError):
        audit.identical(before, after)


@pytest.mark.parametrize("field", ["source", "texts", "versions", "host", "holdout_locked"])
def test_changed_reading_rejected(field):
    with pytest.raises(DataQualityError):
        audit.validate(dict(read(schedule()), **{field: None}), schedule())


def test_missing_duplicate_and_partial_cache_do_not_establish_replay(tmp_path):
    group = schedule()
    path = tmp_path / ("0-" + audit.pin(group))
    with pytest.raises(DataQualityError):
        audit.frozen(tmp_path, 0, group)
    first = read(group)
    audit.persist(path, first)
    temporary = path / "leftover.temp"
    temporary.touch()
    with pytest.raises(DataQualityError):
        audit.frozen(tmp_path, 0, group)
    temporary.unlink()
    audit.persist(path, dict(first, secondary={"00000": {"outcome": "unverified"}}))
    with pytest.raises(DataQualityError):
        audit.frozen(tmp_path, 0, group)
