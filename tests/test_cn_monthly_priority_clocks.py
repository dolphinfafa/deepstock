import pytest

from deepstock.data.store import DataQualityError

from scripts import report_cn_monthly_priority_clocks as audit


def reading(*labels):
    return dict(grid="complete", first=labels[0], last=labels[-1], activity=len(labels),
                positive=hex(sum(1 << (i-570) for i in labels)))


@pytest.mark.parametrize("labels,open_label,first_minute,before,am,pm", [
    ((570, 690, 900), True, True, True, 690, 900),
    ((571, 668), False, True, True, 668, None),
    ((574, 690), False, False, True, 690, None),
    ((630, 690, 781), False, False, False, 690, 781),
    ((631, 690, 781), False, False, False, 690, 781),
    ((781, 900), False, False, False, None, 781),
])
def test_clock_keeps_last_lone_label(labels, open_label, first_minute, before, am, pm):
    result = audit.activity(reading(*labels), labels[0])
    assert result["opening"] is open_label and result["through_0931"] is first_minute
    assert result["before_1030"] is before and (result["morning_last"], result["afternoon_first"]) == (am, pm)


def test_absent_opening_cannot_be_supplied_by_grid_starting_later():
    assert audit.activity(None, None) is None
    assert audit.activity(dict(grid="absent_symbol"), None) is None
    assert audit.activity(reading(571, 690), 571, other=True)["opening"] is None
    with pytest.raises(DataQualityError):
        audit.activity(reading(570, 690), 570, other=True)
    with pytest.raises(DataQualityError):
        audit.activity(None, 570)
    with pytest.raises(DataQualityError):
        audit.activity(dict(reading(571), activity=2), 571)
    with pytest.raises(DataQualityError):
        audit.activity(reading(570, 690), 571)


def test_two_sources_count_as_one_observation():
    row = dict(primary=audit.activity(reading(570, 690), 570),
               secondary=audit.activity(reading(571, 690), 571, other=True), exact=True)
    out = audit.profile([row])
    assert out["through_0931"] == out["before_1030"] == out["both"] == 1
    assert out["first_delta"] == {1: 1}
    assert audit.stats([])["morning_only"] == 0
