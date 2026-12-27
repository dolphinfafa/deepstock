"""Date isolation, overlapping flags and single-term changes in the development history."""
import pytest

from deepstock.data.store import DataQualityError
from scripts import cn_monthly_exception_sources as source
from scripts import cn_monthly_exceptions as report
from scripts import report_cn_comparative_replay as control


def test_every_key_is_unique_even_when_the_information_is_equal():
    row = ["000001.SZ", "20180330", "same"]
    assert source.keyed([row]) == {tuple(row[:2]): ["same"]}
    with pytest.raises(DataQualityError):
        source.keyed([row, row])


def test_a_short_zero_and_missing_long_history_are_not_zero_denominators():
    zero = source.window({"confirmed_zero": 20}, {}, 20)
    absent = source.window({"listing_gap": 1, "quoted_positive": 249}, {}, 250)
    positive = source.window({"quoted_positive": 230, "confirmed_zero": 20}, {"rate": 1}, 250)
    flags = report.markers("original_complete", "none", ["delay"], zero, absent)
    assert flags == ["window_gap"]
    assert report.markers("original_complete", "none", ["halt"], zero, positive) == ["reported_rate"]
    with pytest.raises(DataQualityError):
        source.window({"confirmed_zero": 249}, {}, 250)
    with pytest.raises(DataQualityError):
        report.markers("original_complete", "none", [], absent, None)
    with pytest.raises(DataQualityError):
        report.markers("still_incomplete", "none", [], None, zero)
    with pytest.raises(DataQualityError):
        report.markers("still_incomplete", "none", [], None, dict(zero, missing=["outside"]))


def test_admission_is_not_inferred_from_missing_or_overlapping_flags():
    gap = source.window({"outside": 2, "quoted_positive": 248}, {}, 250)
    result = report.markers("new_gap", "none", ["dispute", "risk", "delay"], None, gap)
    assert result == ["earnings_gap", "window_gap", "cutoff_status"]
    assert report.markers("original_complete", "difference", [], None, None) == ["comparison"]
    with pytest.raises(DataQualityError):
        report.markers("original_complete", "none", ["off"], None, None)
    with pytest.raises(DataQualityError):
        report.markers("original_complete", "none", ["risk", "risk"], None, None)
    counts = report.impact([[result], [[]], [["comparison"]], [["window_gap", "cutoff_status"]]])
    assert counts["union"] == 3 and counts["several"] == 2 and counts["maximum"] == 3
    assert counts["alone"] == {"comparison": 1} and counts["represented"]["cutoff_status"] == 2


def test_later_observation_cannot_affect_dated_exceptions():
    view = [["x", "d", []], ["y", "d", ["window_gap"]], ["z", "d", ["cutoff_status"]]]
    first = report.pin(view)
    out = report.following_observations(view, {("x", "d"): ["off"], ("y", "d"): ["listing"],
                                               ("z", "d"): ["delay", "risk"]})
    assert out["issue"] == out["any_overlap"] == 2 and out["cutoff_overlap"] == 1 and out["following"] == 3
    assert report.pin(view) == first
    with pytest.raises(DataQualityError):
        report.following_observations(view, {("x", "later"): ["off"]})
    with pytest.raises(DataQualityError):
        report.following_observations(view, {("x", "d"): ["unknown"]})
    with pytest.raises(DataQualityError):
        report.report(None, following=True)


def test_unsupported_period_and_verified_repair_stay_distinct():
    old = dict(history="still_incomplete", documentary_sum="fingerprint", strong_columns=False)
    assert report.contributions("still_incomplete", False, old, None) == ["exceptions", "documented"]
    updated = dict(history="advanced_period", unmarked=[True, True], difference="opposite")
    flags = report.contributions("advanced_period", False, dict(old, history="advanced_period", documentary_sum=None),
                                 updated)
    assert "both_clear" in flags and "opposite_clear" in flags and "documented" not in flags
    with pytest.raises(DataQualityError):
        report.contributions("still_incomplete", True, old, None)
    with pytest.raises(DataQualityError):
        report.contributions("original_complete", False, old, None)
    with pytest.raises(DataQualityError):
        report.contributions("advanced_period", False, dict(old, history="advanced_period"), None)


def test_release_lookup_rejects_later_dates_and_suppresses_tokens():
    row = ["current", "20181231", "20190320", "sensitive", ["1"], None, None]
    data = ["000001.SZ", {"1": [row]}, {"1": "hidden"}, None]
    valid = report.histories(data, "000001.SZ", "20190329")
    assert valid["1"]["complete"] and "hidden" not in repr(valid) and "sensitive" not in repr(valid)
    with pytest.raises(DataQualityError):
        report.histories(data, "000001.SZ", "20190320")
    row[5] = "20190330"
    with pytest.raises(DataQualityError):
        report.histories(data, "000001.SZ", "20190329")


@pytest.mark.parametrize("current,annual,prior,later,expected", [
    (5, 5, 9, 11, "opposite"), (-5, -5, -9, -11, "opposite"), (4, 7, -2, 3, "same_sign"),
    (1, 1, 2, -5, "zero"), (2, 1, -10, 3, "zero"), (10 ** 25, 0, 3, 4, "same_sign"),
])
def test_single_subtractive_term_changes_by_the_exact_signed_difference(current, annual, prior, later, expected):
    a, b, kind = control.change(current, annual, prior, later)
    assert kind == expected and b - a == prior - later


def test_no_change_or_ambiguous_amount_never_assigns_a_direction():
    for v in (1.0, True, None, 3):
        with pytest.raises(DataQualityError):
            control.change(0, 7, 3, v)
    case = dict(state="ambiguous", version="k", result="unresolved")
    assert "sensitivity_unresolved" in report.label_comparison(case, "k", "ambiguous")
    with pytest.raises(DataQualityError):
        report.label_comparison(case, "k", "none")
    with pytest.raises(DataQualityError):
        report.label_comparison(dict(case, result="opposite"), "k", "ambiguous")
    with pytest.raises(DataQualityError):
        report.label_comparison(case, "x", "ambiguous")


def dated():
    values = {control.amount(x): x for x in (100, 200, 275, 350)}
    annual, current, prior, next_year = values.keys()
    code, cut = "000001.SZ", "20190531"
    cells = [["current", "20190331", "20190420", current, ["1"], None, None],
             ["annual", "20181231", "20190328", annual, ["1"], None, None],
             ["interim", "20180331", "20180421", prior, ["1"], "20190423", next_year]]
    item = [code, "20180331", "20180421", prior, "20190423", next_year, cut,
            "interim", "20190331", "20190420", "previously_available"]
    history = dict(prior=[["20180421", [["1", prior]]]], current=[["20190420", [["1", current]]]],
                   intervening=[["20190328", [["1", annual]]]], comparison=[["20190423", [["4", next_year]]]])
    flags = dict(state="different", prior_dates="single_day", annual_dates="single_day", current_dates="single_day",
                 cutoff_update=False, current_and_other=False, matching_earlier_version=False)
    version = [code, {"1": cells, "joined": cells}, {"joined": control.amount(25)}, "different"]
    return dict(item=item, **history, attributes=flags), version, values


def test_same_sign_components_can_change_the_sign_of_the_total():
    item, version, values = dated()
    digest = control.pin(version)
    result = control.evaluate(item, digest, version, values)
    assert result["state"] == "different" and result["result"] == "opposite" and result["order"] == "after"
    assert control.pin(version) == digest
    item["item"][6] = "20190423"
    with pytest.raises(DataQualityError):
        control.evaluate(item, digest, version, values)


def test_ambiguous_comparison_cannot_become_a_new_arithmetic_input():
    item, version, values = dated()
    item["item"][5] = "?"
    item["comparison"][0][1].append(["4", control.amount(275)])
    item["attributes"]["state"] = "includes_prior"
    version[1]["joined"][-1][-1] = "?"
    version[-1] = "ambiguous"
    result = control.evaluate(item, control.pin(version), version, values)
    assert result["result"] == "unresolved" and result["state"] == "ambiguous"
    with pytest.raises(DataQualityError):
        control.evaluate(item, "different", version, values)
