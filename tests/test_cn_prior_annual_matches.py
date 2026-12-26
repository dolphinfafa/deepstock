"""Annual reconciliation, disclosure chronology and the separate allocation check."""
import pytest

from deepstock.data.store import DataQualityError
from scripts import report_cn_prior_annual_matches as m
from scripts.report_cn_correction_evidence import amount

Q = [8, *[amount(x) for x in (12, 17, -11, 32, 12, 29, 18, 50)]]
T = Q[-1]
F = [["0", "20191020", Q[5]], ["1", "20191020", Q[6]]]


def who(**kw):
    return dict(dict(code="000001", period="20181231", day="20190403", status="direct",
                     org="one", name="firm", title="unmarked"), **kw)


def paper(**kw):
    return dict(dict(period="20181231", complete=True, common=[[6, "summary", T]], conflict=[False],
                     quarters=[Q], competing=False, checked_sum=True, balanced=True), **kw)


def evidence(period, before, *, source=None, firm=None, strict=True):
    return m.quarterly(["x"], {"x": source or paper()}, {"x": firm or who()}, T, period,
                       amount(before), F, strict=strict)


def test_duration_and_separate_prior_comparison_matches():
    assert evidence("20180331", 13)["state"] == "comparison"
    assert evidence("20180331", 13)["flag"] == "0"
    assert evidence("20180630", 29)["state"] == "both"
    assert evidence("20180630", 33)["flag"] == "1"
    assert evidence("20180930", 18)["state"] == "prior"
    assert evidence("20180930", -11)["state"] == "neither"
    assert evidence("20180930", 12)["flag"] == "none"
    for invalid in ("20170930", "20181231"):
        with pytest.raises(DataQualityError):
            evidence(invalid, 0)


@pytest.mark.parametrize("reason,extra", [("absent", dict(quarters=[], checked_sum=False, balanced=False)),
                                         ("unbalanced", dict(balanced=False)), ("conflict", dict(competing=True))])
def test_no_subtotal_without_a_checked_annual_and_all_four_quarters(reason, extra):
    value = evidence("20180331", 12, source=paper(**extra))
    assert value["state"] == reason and value["flag"] == "none" and value["annual"] == "match"


def test_never_choose_a_disputed_or_renamed_comparative_by_amount():
    assert evidence("20180331", 12, source=paper(common=[[6, "statement", amount(80)]]))["annual"] == "different"
    for status in ("name_only", "conflict"):
        assert evidence("20180331", 12, firm=who(status=status))["annual"] == "identity"
        assert evidence("20180331", 12, firm=who(status=status), strict=False)["annual"] == "match"
    assert evidence("20180331", 12, firm=who(title="cancelled"), strict=False)["annual"] == "cancelled"
    bad = Q[:]
    bad[6] = amount(101)
    with pytest.raises(DataQualityError):
        evidence("20180630", 29, source=paper(quarters=[bad, Q]))
    with pytest.raises(DataQualityError):
        evidence("20180630", 29, source=paper(quarters=[Q[:-1] + [amount(51)]]))


def test_annual_name_check_does_not_chain_or_use_a_newer_publication():
    names = {"a": who(status="name_only")}
    r = who(period="20180930", day="20181031")
    for changed in (dict(title="revised"), dict(code="000002"), dict(org="two"), dict(name="other"),
                    dict(period="20181231"), dict(day="20190403"), dict(day="20170402", period="20170331"),
                    dict(status="earlier")):
        assert m.extend(names, {"p": dict(r, **changed)}, {"a": paper()}) == names
    assert m.extend(names, {"p": r}, {"a": paper(complete=False)}) == names
    extra = m.extend(names, {"p": r}, {"a": paper()})
    assert names["a"]["status"] == "name_only"
    assert extra["a"]["supports"] == ["p"] and extra["a"]["status"] == "earlier"


def test_same_day_and_late_updates_are_kept_out_of_the_original_match():
    item = ["000001.SZ", "20180930", "20181022", amount(18), "20191020", amount(22), "20191031",
            "interim", "20190930", "20191020", "archive"]
    earlier = dict(item=item, group="opposite", supported=True, both_direct=True, explicit=False,
                   stable_own=True, exact_earlier=False, version={"prior": {"own": ["a"]}, "current": {"own": ["b"]}})
    source = dict(item=item, intervening=[["20190403", [["1", T]]]], annual_comparison=[], marks=F)
    periods = {"20190403": ["original"], "20191030": ["updated"], "20191031": ["too_late"]}
    dates = {("000001", "20181231"): periods}
    identities = {"a": who(), "b": who()}
    reports = {"original": paper(), "updated": paper(common=[[11, "summary", amount(21)]])}
    annual = {"original": who(), "updated": who(day="20191030")}
    def result():
        return m.compare(source, earlier, dates, reports, annual, identities)
    got = result()
    assert got["same_name"] and got["reconciled"] and got["same_side"] == "prior"
    assert got["own"] == "match" and got["latest"] == "different" and not got["stable"]
    assert got["clock"]["revisions"] == ["updated"]
    identities["a"]["name"] = "other"
    assert result()["joint"] and not result()["same_name"]
    periods["20190403"].append("competing")
    assert result()["own"] == "tie" and not result()["joint"]
