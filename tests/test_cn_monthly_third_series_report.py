"""Use only directly comparable third displays for a dated arbitration check."""
import pytest

from deepstock.data.store import DataQualityError


from scripts.cn_monthly_third_series import chunk, jobs
from scripts.report_cn_monthly_third_series import audit, describe, label, merge, pin, precision, use, windows


def test_merge_rejects_shifted_or_repeated_series():
    job = jobs(1)[-1]
    block = {"20130104": dict(rate="token", printed_zero=False)}
    rows = {job[0]: {}}
    packet = chunk(job, "r", "h", block)
    expected = dict(code=job[0], start=job[1], end=job[2], proof=pin(packet), positive=1, measured=1, zero=0)
    seen = set()
    merge(rows, seen, packet, job, expected)
    assert rows[job[0]] == block
    with pytest.raises(DataQualityError):
        merge(rows, seen, packet, job, expected)
    for change in (dict(start="20130102"), dict(proof="other"), dict(positive=3)):
        with pytest.raises(DataQualityError):
            merge({job[0]: {}}, set(), packet, job, dict(expected, **change))


def test_gaps_never_become_published_zero_rates():
    assert label(None) == "absent" and label(dict(measured=False)) == "no_rate"
    gap = dict(day="20130104", status="halt")
    assert audit("a", gap, None, None, None, None)["comparison"] == "gap"
    assert audit("a", gap, dict(x=1), None, None, None)["comparison"] == "extra"
    with pytest.raises(DataQualityError):
        audit("a", gap, None, dict(clock="later"), None, None)


def test_volume_mismatch_kept_apart_from_rate_support():
    test = dict(close=True, lots="other", separated=True, rounding="first", inclusive="first")
    row = dict(quote=True, public=True, comparison="first", check=test)
    stats = describe([row, dict(row, check=dict(test, lots="exact"))])
    assert stats["label"] == {"first": 2} and stats["comparable"] == {"first": 1}
    assert stats["distinct"] == 2 and stats["price"] == 2


def test_publication_join_and_repeated_windows():
    record = dict(issuer="s", day="01", earliest="02", clock="later")
    notice = dict(issuer="s", day="01", clock="later", comparison="first", check=dict(close=True, lots="exact", separated=True))
    row = dict(issuer="s", cutoff="03", normal=True, single=False, dated=[[0, 20, "between"]])
    link = use(row, [record], {("s", "01"): notice})
    assert windows([link], 20)["uses"] == 0
    result = windows([link], 250)
    assert result["uses"] == 1 and result["associated"] == result["distinct"] == {"first": 1}
    with pytest.raises(DataQualityError):
        use(dict(row, cutoff="02"), [record], {("s", "01"): notice})
    with pytest.raises(DataQualityError):
        windows([link], 19)


def test_same_month_counts_multiple_uses_once():
    a = dict(age=0, support="neither", distinct=True, confirmed=True)
    b = dict(a, age=19, confirmed=False)
    rows = [dict(links=[a, b])]
    assert windows(rows, 1)["uses"] == 1
    result = windows(rows, 20)
    assert result["categories"] == {"neither": 2} and result["associated"] == result["distinct"] == {"neither": 1}


@pytest.mark.parametrize("qty,lower,upper,up,down,even", [
    (200, True, True, True, True, True), (249, True, False, True, True, True),
    (250, True, False, False, True, True), (350, True, False, False, True, False),
    (250, False, True, True, False, False), (350, False, True, True, False, True),
    (251, False, True, True, True, True),
])
def test_all_whole_lot_policies(qty, lower, upper, up, down, even):
    flags = dict(lower=lower, upper=upper, half=qty%100 == 50, lots="nearest" if up else "other")
    result = precision(flags, qty)
    assert result["half_up"] == up and result["half_down"] == down and result["even"] == even
    with pytest.raises(DataQualityError):
        precision(dict(flags, half=not flags["half"]), qty)
