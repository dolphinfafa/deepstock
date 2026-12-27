from datetime import datetime, timedelta, timezone

import pytest

from deepstock.data.store import DataQualityError
from scripts import report_sec_news_cutoff as checks

START = datetime(2024, 5, 7, 15, 0, tzinfo=timezone.utc)
SECOND = timedelta(seconds=1)


def test_earlier_of_acceptance_and_start_of_public_minute_is_strict():
    before = checks.timing(START - SECOND, START + SECOND, START)
    assert before["early"] and before["before_sec"] and not before["lead"]
    at = checks.timing(START, START + SECOND, START)
    assert at["timing"] == "release_minute" and at["before_sec"] and not at["early"]
    after = checks.timing(START + 60 * SECOND, START, START)
    assert after["timing"] == "after_release_minute"
    prior = checks.timing(START - SECOND, START - SECOND, START)
    assert prior["timing"] == "sec_first" and not prior["early"] and not prior["before_sec"]
    assert checks.timing(START - checks.LAG, START, START)["lead"]
    assert not checks.timing(START - checks.LAG, START - SECOND, START)["lead"]


def test_new_york_day_and_missing_release_minutes():
    midnight = START.replace(hour=4)
    fresh = checks.timing(midnight - SECOND, midnight, midnight)
    assert fresh["preceding_date"] and fresh["early"] and not fresh["lead"]
    unknown = checks.timing(START - 3 * checks.LAG, START, None)
    assert unknown["before_sec"] and not unknown["early"] and unknown["timing"] == "unknown"
    with pytest.raises(DataQualityError):
        checks.timing(START, START, START + SECOND)
    with pytest.raises(DataQualityError):
        checks.timing(START.replace(tzinfo=None), START, START)


def test_dictionary_hits_are_not_a_match_to_a_financial_concept():
    basic = dict(title="Consensus survey", description="Earnings-per-share. Other project costs $0.05.",
                 tickers=["TEST", "TEST.B"])
    assert all(checks.features(basic, ["TEST", "TEST.B"]).values())
    assert not checks.features(basic, ["TEST"])["issuer_only"]
    plain = dict(basic, title="Preconsensus", description="Steps taken. $X")
    assert checks.features(plain, ["TEST", "TEST.B"]) == dict(consensus=False, eps=False, issuer_only=True,
                                                               amount=False)
    with pytest.raises(DataQualityError):
        checks.features(basic, ["DIFFERENT"])


def test_joint_window_counts_are_event_level_and_multiple_tickers_do_not_qualify():
    item = dict(index=0, q=1, joint=True, paired=True, guidance=True, eps=True, amount=True, timed=True,
                fingerprint="one", issuer_only=True, **checks.timing(START - 2 * checks.LAG, START, START))
    other = dict(item, index=55, q=2, joint=False, paired=False, issuer_only=False)
    result = checks.counts([item, dict(item, fingerprint="two"), other])
    assert result["all"]["distinct"] == result["early_eps_amount"]["events"] == 2
    assert result["early_issuer_eps_amount"]["pairs"] == 2
    assert result["early_issuer_eps_amount"]["events"] == result["early_issuer_eps_amount"]["joint"] == 1
    assert result["all"]["quarters"] == [1, 1, 0, 0]
