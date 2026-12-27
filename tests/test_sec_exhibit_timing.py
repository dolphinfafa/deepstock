"""Signed register checks and serial timing controls, without opening a pilot or a local receipt."""
from copy import deepcopy

import pytest

from deepstock.data.store import DataQualityError
from scripts import report_sec_exhibit_timing as reader


def test_order_statistics_are_nearest_rank_and_include_the_worst_member():
    data = reader.describe(list(range(20, 0, -1)))
    assert data == dict(n=20, p50=10, p95=19, maximum=20, total=210)
    assert reader.describe([5])["p95"] == 5
    for bad in ([], [False], [1, 0], [1, 0.5], [-1]):
        with pytest.raises(DataQualityError):
            reader.describe(bad)


def test_exact_deadline_does_not_count_as_room_before_a_decision():
    result = reader.bounds([5, 2, 7, 4], 2, 12)
    assert result["longest"] == 7 and result["stress"] == 12 and result["serial_overrun"]
    assert not result["single_overrun"]
    with pytest.raises(DataQualityError):
        reader.bounds([1], 2, 100)


def test_all_inputs_stay_in_their_original_strata():
    row = dict(checks={"q": dict(cells=0, paired=False), "k": dict(cells=0, paired=False)})
    assert reader.cohort(row) == "no_cells"
    row["checks"]["q"]["cells"] = 10
    assert reader.cohort(row) == "dated_only"
    row["checks"]["k"] = dict(cells=4, paired=True)
    assert reader.cohort(row) == "paired"


def test_changed_proof_partial_batch_or_inconsistent_elapsed_time_fails():
    known = ["v1", "v2"]
    batch = dict(records=[[1, "v2", 200], [0, "v1", 10]], elapsed=220, cpu=100, extraction=reader.PROOF)
    assert reader.analyze(batch, [1, 0], known)["events"]["maximum"] == 200
    for bad in (dict(records=batch["records"][:1]), dict(cpu=-1), dict(elapsed=209), dict(extraction="v"),
                dict(records=[[1, "v1", 200], [0, "v2", 10]])):
        with pytest.raises(DataQualityError):
            reader.analyze(dict(batch, **bad), [1, 0], known)
    with pytest.raises(DataQualityError):
        reader.analyze(batch, [0, 1], known)


def test_stress_uses_each_distinct_event_once_not_three_times():
    events = [dict(i=i, checks={"q": dict(paired=i % 2, cells=i % 4)}, documents={"file": i}) for i in range(200)]
    rows = {k: [[i, reader.pin(events[i]), 10 if i == 0 else 1] for i in order] for k, order in reader.ORDERS.items()}
    batches = {k: dict(records=v, elapsed=300, cpu=270, extraction=reader.PROOF) for k, v in rows.items()}
    data = dict(runs=batches, input=reader.PROOF, headers=reader.EVIDENCE, at="2026-12-26T10:30:00+00:00",
                **reader.LOCKS)
    result = reader.summarize(data, events)
    assert result["separate_reference"]["stress"] == 32 and result["maxima"]["n"] == 200
    assert result["groups"]["extraction"]["paired"]["n"] == 100
    bad = deepcopy(data)
    bad["runs"]["shift"]["records"].pop()
    with pytest.raises(DataQualityError):
        reader.summarize(bad, events)
    with pytest.raises(DataQualityError):
        reader.summarize(dict(data, historical_delivery_verified=True), events)


def test_measurement_cannot_be_assumed_when_checking_an_existing_receipt(tmp_path):
    for options in ({}, {"replay": "../unknown"}, {"replay": "x", "measure": True}, {"replay": "x", "save": True}):
        with pytest.raises(DataQualityError):
            reader.report(tmp_path, **options)
