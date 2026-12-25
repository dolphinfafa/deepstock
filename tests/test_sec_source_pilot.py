"""The SEC source diagnostic must preserve original clocks and distinguish unknown timing."""
from pathlib import Path

import pytest

from deepstock.data.store import DataQualityError
from scripts.report_sec_source_pilot import (
    CLOCKS, GUIDANCE, LATE, PHRASE, check_clock, compare_reading, phrase_hits, report, table,
)


def test_frozen_public_check():
    result = report()
    assert result["clocks"]["relative_to_acceptance"] == dict(earlier=29, later=4, same_minute=2, unknown=2)
    assert result["clocks"]["relative_to_session"] == dict(earlier=3, same=32, unknown=2)
    assert result["clocks"]["earlier"] == {"69": "2024-04-24", "102": "2024-08-20", "126": "2024-07-25"}
    assert result["guidance"]["agreement"] == dict(both=7, neither=14, reading_only=9, phrase_only=0)
    assert result["guidance"]["unscored"] == 2
    assert not result["orders_authorized"] and not result["historical_delivery_verified"]
    assert result["trials_run"] == 0 and "native" not in result


@pytest.mark.parametrize("index", [118, 169])
def test_eight_thirty_in_both_seasons(index):
    row = table(CLOCKS, GUIDANCE | LATE)[index]
    assert row["clock_et"] == "08:30"
    assert check_clock(row)["decision"] == "same"
    assert check_clock(dict(row, clock_et="08:29"))["decision"] == "earlier"
    with pytest.raises(DataQualityError):
        check_clock(dict(row, clock_et=""))
    with pytest.raises(DataQualityError):
        check_clock(dict(row, recorded_session=row["filed"]))


def test_same_displayed_minute_missing_clock_and_after_hours():
    clocks = table(CLOCKS, GUIDANCE | LATE)
    row = clocks[102]
    assert check_clock(dict(row, clock_et="08:45"))["relation"] == "same_minute"
    assert check_clock(clocks[3]) == check_clock(clocks[181]) == dict(relation="unknown", decision="unknown")
    with pytest.raises(DataQualityError):
        check_clock(dict(clocks[181], clock_et="08:15"))
    assert check_clock(clocks[4])["decision"] == "same"
    assert check_clock(clocks[69])["candidate_session"] == "2024-04-24"


def test_unreviewed_evidence_is_rejected(tmp_path):
    (tmp_path / CLOCKS).write_text("index,accession\n", encoding="ascii")
    with pytest.raises(DataQualityError):
        table(CLOCKS, set(), docs=tmp_path)
    with pytest.raises(DataQualityError):
        table(CLOCKS, GUIDANCE)
    with pytest.raises(DataQualityError):
        compare_reading([{"label": "unknown", "rule_hits": ""}])


def test_frozen_phrase_is_deliberately_literal():
    assert phrase_hits("Reiterated FY24 outlook. Raises its earnings guidance.") == "reiterated raises"
    assert phrase_hits("Increasing FY24 outlook. EPS guidance raised.") == ""
    assert phrase_hits("Never cut guidance. A sector lowers A B C D E outlook.") == ""
    assert phrase_hits("The issuer never raised guidance.") == "raised"
    plan = Path("docs/research/us-guidance-plan-20261225.md").read_text(encoding="utf-8")
    assert PHRASE.pattern in plan.splitlines()
