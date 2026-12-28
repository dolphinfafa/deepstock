"""Do not turn a single disputed source date into many independent facts."""
import pytest

from deepstock.data.store import DataQualityError


from scripts.report_cn_monthly_single_observation import historical, links, ordinary, totals


DAYS = ["20131114", "20131115", "20131118"]
MASTER, LEGACY = "001872.SZ", "000022.SZ"
DAY = dict(historical=LEGACY, age=1, day=DAYS[0], original="master_only")
ROW = dict(issuer=MASTER, cutoff=DAYS[1], days=[DAY], group="market", retrospective={"comparison": "none"})


def test_mixed_windows_counted_separately():
    later = dict(ROW, cutoff=DAYS[2], days=[dict(DAY, age=2)])
    mixed = dict(ROW, days=[DAY, dict(DAY, day=DAYS[1], age=0)])
    single, others = links([ROW, later, mixed], DAYS)
    key = MASTER, DAYS[0]
    assert len(single) == 1 and len(single[key]) == 2 and others[key] == 1
    out = totals([dict(links=single[key], checks=dict(quantity=True), repeated_elsewhere=others[key])])
    assert out["short"] == out["months"] == 2 and out["cutoff"] == 0 and out["other_uses"] == 1
    assert out["tests"] == {"quantity": [1, 2]}


@pytest.mark.parametrize("rows", [
    [ROW, ROW], [dict(ROW, days=[dict(DAY, age=2)])], [dict(ROW, days=[dict(DAY, historical=MASTER)])],
    [dict(ROW, days=[dict(DAY, secondary="later")])], [dict(ROW, group="structure")],
])
def test_no_extra_alias_or_provenance(rows):
    with pytest.raises(DataQualityError):
        links(rows, DAYS)


def test_missing_historic_bar_and_identical_basic():
    master = dict(ts_code=MASTER, trade_date=DAYS[0])
    original = dict(master, ts_code=LEGACY)
    def read(first, second):
        return lambda d, t: first if t == "daily" else second
    result = historical(read([master], [master, original]))
    assert (result["primary"], result["secondary"]) == (1, 2)
    for bars, basic in (([original], [original]), ([master], [dict(original, x=True), master]),
                        ([master], [master]), ([master, original], [original]), ([master], [original, original])):
        with pytest.raises(DataQualityError):
            historical(read(bars, basic))


BASE = dict(group="case", day=DAYS[0], code=LEGACY)
UNIT = dict(BASE, price_equal=True, amount_equal=True, close_conflict=False, positive=False, secondary_positive=True,
            first={"tests": {"original": {"first": True}}}, second={"tests": {"original": dict(second=True, wide=True)}})
PAIR = dict(BASE, price=True, shares=True, within_rate=True, label="renumbered", zero_original=True)


def test_different_registry_paths():
    assert ordinary("master_only", UNIT, PAIR, None, None)["category"] == "historical_code"
    assert ordinary("zero_one", UNIT, PAIR, None, None)["category"] == "printed_zero"
    with pytest.raises(DataQualityError):
        ordinary("zero_one", dict(UNIT, positive=True), PAIR, None, None)
    with pytest.raises(DataQualityError):
        ordinary("master_only", UNIT, dict(PAIR, label=""), None, None)
    with pytest.raises(DataQualityError):
        ordinary("master_only", UNIT, dict(PAIR, shares=False), None, None)


def test_closing_comparison_retains_both_results():
    key = dict(group="case", day="20200318", code="603005.SH")
    info = dict(UNIT, **key, amount_equal=False, study=False, first={"tests": {"original": {"first": False}}})
    evidence = dict(PAIR, **key, shares=False, within_rate=False)
    raw = dict(total=dict(both=False), remainder=dict(both=False))
    close = dict(side="case", day=key["day"], code=key["code"], primary=raw,
                 secondary=dict(raw, remainder=dict(both=True)), different=False, same_price=True,
                 grid=True, zero=False, secondary_same=True)
    actual = ordinary("rate_disagreement", info, evidence, None, close)
    assert not actual["quantity"] and actual["other_subtracted"] and not actual["subtracted"]
    with pytest.raises(DataQualityError):
        ordinary("rate_disagreement", info, evidence, None, dict(close, grid=False))
