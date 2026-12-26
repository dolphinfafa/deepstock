from copy import deepcopy

import pytest

from deepstock.data.store import DataQualityError
from scripts.report_cn_correction_evidence import amount
from scripts.report_cn_residual_terms import layout, parent, replay


def build(comparison=False):
    code = "601558.SH" if comparison else "001872.SZ"
    category = "prior_comparison" if comparison else "prior_original"
    year = "2011" if comparison else "2018"
    older = str(int(year) - 1)
    end = year + "0930"
    day = year + "1031"
    key = "60140358" if comparison else "3"
    docs, values, parts, terms = {}, {}, {}, []
    inputs = [("annual", older + "1231", year + "0307", 100, "1"),
              ("current", end, day, 50, key),
              ("interim", older + "0930", day if comparison else older + "1030", -40, "2")]
    for role, period, stamp, value, k in inputs:
        embedded = role == "interim" and comparison
        source = "prior_comparison" if embedded else "feed"
        path = "finalpage/" + stamp[:4] + "-" + stamp[4:6] + "-" + stamp[6:] + "/" + k + ".PDF"
        if not embedded:
            docs[path] = ["601558" if comparison else "000022", "unused"]
            values[k] = [value, -40]
        parts[role] = dict(period=period, stamp=stamp, token=amount(value), evidence=source,
                           releases=[] if embedded else [[stamp, "unmarked", source, path]],
                           issues=[source] if embedded else [])
        terms.append([role, period, stamp, amount(value), source, None])
    cut = "20120330" if comparison else "20190131"
    row = dict(c=code, cut=cut, category=category, terms=terms, trailing_sha256=amount(190), warnings=[])
    observed = dict(c=code, cut=cut, cohort=category, parts=parts, complete=not comparison,
                    issues=["prior_comparison"] if comparison else [], signed=amount(190))
    return row, observed, docs, values


def test_earlier_code_used_at_publication_including_later_cutoffs():
    row, obs, docs, values = build()
    assert not replay(row, obs, docs, values)["issues"]
    docs[next(iter(docs))][0] = "001872"
    with pytest.raises(DataQualityError, match="issuer"):
        replay(row, obs, docs, values)


def test_comparative_requires_actual_date_and_prior_column():
    row, obs, docs, values = build(True)
    result = replay(row, obs, docs, values)
    assert result["issues"] == ["prior_comparison"]
    assert result["disclosures"]["current"] == result["disclosures"]["interim"]
    early = deepcopy(row)
    early["terms"][2][2] = "20101031"
    wrong = deepcopy(obs)
    wrong["parts"]["interim"]["stamp"] = "20101031"
    with pytest.raises(DataQualityError, match="comparison"):
        replay(early, wrong, docs, values)
    values["60140358"][1] = 40
    with pytest.raises(DataQualityError, match="component"):
        replay(row, obs, docs, values)


@pytest.mark.parametrize("change", ["same_day", "withdrawn", "year", "ttm", "replacement", "warning"])
def test_fail_closed(change):
    row, obs, docs, values = build()
    part = obs["parts"]["current"]
    if change == "same_day":
        row["cut"] = obs["cut"] = part["stamp"]
    if change == "withdrawn":
        part["releases"][0][1] = "cancelled"
    if change == "year":
        row["terms"][2][1] = obs["parts"]["interim"]["period"] = "20160930"
    if change == "ttm":
        row["trailing_sha256"] = obs["signed"] = amount(110)
    if change == "replacement":
        path = "finalpage/2018-11-03/4.PDF"
        docs[path] = ["000022", "unused"]
        values["4"] = [500, -40]
        part["releases"].append(["20181103", "revised", "feed", path])
        part["issues"] = ["revised"]
    if change == "warning":
        row["warnings"] = ["later_comparative"]
    with pytest.raises(DataQualityError):
        replay(row, obs, docs, values)


def test_quarter_is_distinct_from_year_to_date_and_percent():
    label = "\u5f52\u5c5e\u4e8e\u4e0a\u5e02\u516c\u53f8\u80a1\u4e1c\u7684\u51c0\u5229\u6da6(\u5143)"
    assert parent(label + " 1,234.56 12.25% -7,654.32", 2, summary=True) == [123456, -765432]
    for s in ["\u6263\u9664\u975e\u7ecf\u5e38\u6027\u635f\u76ca 1,234.56", " 1,234.56% 7,654.32", " - 1,234.56 7,654.32"]:
        with pytest.raises(DataQualityError):
            parent(label + s, 1)
    with pytest.raises(DataQualityError):
        layout("\u5408\u5e76\u672c\u62a5\u544a\u671f\u5229\u6da6\u8868", "61701446", "20120930")
    with pytest.raises(DataQualityError):
        layout("\u5408\u5e76\u5229\u6da6\u8868\u672c\u671f\u91d1\u989d(7-9\u6708)\u4e0a\u671f\u91d1\u989d(7-9\u6708)", "60140358", "20110930")
