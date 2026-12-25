"""The SEC source diagnostic must preserve original clocks and distinguish unknown timing."""
from pathlib import Path

import pytest

from deepstock.data.store import DataQualityError
from scripts.report_sec_source_pilot import (
    CALLS, CLOCKS, GUIDANCE, LATE, MATCHES, PHRASE, WIRES, call_bounds, check_clock, compare_reading,
    matched_clocks, phrase_hits, report, table,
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
    assert result["document_markers"] == {"item_heading": 200, "primary_rule": 0,
                                         "has_exhibit": 198, "exhibit_rule": 27}
    assert result["matched_wires"]["relative_to_acceptance"] == {"earlier": 8, "later": 1, "same_minute": 6}
    assert result["matched_wires"]["also_in_targeted_review"] == 5
    assert result["matched_wires"]["relative_to_session"] == {"same": 15}


def test_call_start_is_a_bound_and_earlier_news_can_remove_a_call():
    checks = report()["calls"]
    assert checks["material"] == dict(schedule=19, qa=8, indexed_qa=2, prepared=2, different_event=1)
    assert checks["start_only"] == {"start_too_late": 15, "start_possible": 16}
    assert checks["with_questions"] == {"start_possible": 6, "not_ruled_out": 5,
                                        "start_too_late": 4, "ruled_out": 5}
    assert checks["also_earlier_wire"] == {"start_too_late": 1}
    assert not checks["historical_receipt_verified"]
    clocks = table(CLOCKS, GUIDANCE | LATE)
    calls = table(CALLS, GUIDANCE)
    with pytest.raises(DataQualityError):
        call_bounds({150: dict(calls[150], scheduled_end_et="07:30")}, clocks)
    with pytest.raises(DataQualityError):
        call_bounds({155: dict(calls[155], evidence_page="")}, clocks)
    with pytest.raises(DataQualityError):
        matched_clocks({1: dict(table(WIRES, MATCHES)[1], clock_et="00:00")}, clocks)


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
