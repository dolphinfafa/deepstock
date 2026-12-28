"""Minimize the supplemental requests on a fixed calendar."""
import pytest

from deepstock.data.store import DataQualityError
from scripts.cn_control_daily_inventory import CANDIDATES, LABELS, POSITIVE, blocks, requests, split


def test_exchange_holes_and_long_weekends():
    calendar = ["20131227", "20131230", "20131231", "20140102"]
    chosen = {calendar[i] for i in (0, 1, 3)}
    assert blocks(calendar, chosen) == [calendar[:2], calendar[3:]]
    assert blocks(calendar, set()) == []
    for seq in (calendar[::-1], calendar+calendar[:1], calendar[:2]):
        with pytest.raises(DataQualityError):
            blocks(seq, chosen)


def test_held_days_and_halts_do_not_reappear():
    days = list("abcdefg")
    flags = {s: ["1" if s != "e" else "0"] for s in days}
    spans = [[LABELS[POSITIVE], "a", "b", 2], ["pause", "c", "c", 1], [LABELS[POSITIVE], "d", "g", 4]]
    result = split(days, spans, {"a"}, flags)
    assert result == dict(sessions=7, positive=6, held=1, remaining=4, other_status=1,
                          blocks=[["b"], ["d"], ["f", "g"]])
    for early in ({"e"}, {"c"}):
        with pytest.raises(DataQualityError):
            split(days, spans, early, flags)
    for intervals in (spans+spans[:1], spans[1:]):
        with pytest.raises(DataQualityError):
            split(days, intervals, set(), flags)


def test_probe_each_series_before_the_following_requests():
    packet = dict(records={k: dict(blocks=[["x"], ["y"]]) for k in CANDIDATES})
    first = requests(packet, True)
    assert [c for c, _ in first] == sorted(CANDIDATES)
    assert requests(packet, False) == first+[(c, ["y"]) for c in sorted(CANDIDATES)]
    packet["records"][first[0][0]]["blocks"][1].append("x")
    with pytest.raises(DataQualityError):
        requests(packet, False)
