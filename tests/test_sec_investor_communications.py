"""Keep financial horizons, event dates and the two dated public versions distinct."""
from copy import deepcopy

import pytest

from deepstock.data.store import DataQualityError
from scripts.report_sec_investor_communications import ANCHORS, DATES, MATERIALS, REVIEW, marks, qualify, receipt


def sample():
    return dict(i=65, cik=50863, period="2024-03-30", tags={"revenue": True},
                prior=dict(cik=50863, filed="2024-01-25", accepted="2024-01-25T21:00:00+00:00"),
                event=dict(cik=50863, filed="2024-04-25", accepted="2024-04-25T20:05:00+00:00"),
                minute="2024-04-25T20:01:00+00:00")


def test_fixed_review_keeps_missing_speech():
    assert len(REVIEW) == 9 and {r[0] for r in REVIEW} == DATES.keys()
    assert {r[0] for r in REVIEW if r[2] == "presentation"} == MATERIALS.keys() == {65, 186}
    assert all(r[2] != "presentation" for r in REVIEW if r[0] == 129)
    assert len({r[3] for r in REVIEW}) == 9


@pytest.mark.parametrize("stamp", ["2024-01-25", "2024-04-25", "2024-04-26", "2023-12-31"])
def test_non_interior(stamp):
    with pytest.raises(DataQualityError):
        qualify(sample(), stamp)


def test_boundary_is_the_earlier_eastern_day():
    row = sample()
    assert qualify(row, "2024-04-24") == ["2024-01-25", "2024-04-25"]
    row["minute"] = "2024-04-25T02:05:00+00:00"
    assert qualify(row, "2024-04-23")[-1] == "2024-04-24"
    with pytest.raises(DataQualityError):
        qualify(row, "2024-04-24")
    row["minute"] = "2024-04-25T20:01:00+00:00"
    row["event"]["accepted"] = "2024-04-25T03:59:59+00:00"
    with pytest.raises(DataQualityError):
        qualify(row, "2024-04-24")


@pytest.mark.parametrize(("name", "bad"), [
    ("minute", "2024-04-25T20:00:00"), ("period", "2023-12-30"),
    ("cik", 123), ("tags", {"revenue": False}),
])
def test_incorrect_case(name, bad):
    row = sample()
    row[name] = bad
    with pytest.raises(DataQualityError):
        qualify(row, "2024-04-02")


@pytest.mark.parametrize("i", [65, 186])
def test_late_file_and_scope_anchors(i):
    pages = [""] * MATERIALS[i][1]
    for p, signals in ANCHORS[i].items():
        pages[p - 1] = " ".join(signals).upper()
    original = deepcopy(pages)
    result = marks(i, pages)
    assert result["anchors"] == list(ANCHORS[i])
    assert pages == original
    with pytest.raises(DataQualityError):
        marks(i, pages[:-1])
    pages[32 if i == 65 else 74] = "Outlook for an unspecified fiscal year"
    with pytest.raises(DataQualityError):
        marks(i, pages)
    with pytest.raises(DataQualityError):
        receipt(i, b"%PDF-1.6 fake", b"{}", sample())
