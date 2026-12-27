"""Ensure that local OCR only locates pages and that earlier issuer windows are complete."""
from copy import deepcopy
from datetime import datetime, timedelta, timezone

import pytest

from deepstock.data.store import DataQualityError
from scripts import cn_comparative_issuer as issuer
from scripts import report_cn_lead_images as scan
from scripts.capture_cn_lead_images import record


def words(s):
    return [[[1, 2, 3, 4, word] for word in s.split()]]


def test_one_reader_keeps_ocr_flags_at_the_printed_page():
    first = words("2016\u5e74\u534a\u5e74\u5ea6\u62a5\u544a \u5408\u5e76\u5229\u6da6\u8868 \u8c03\u6574\u524d \u8c03\u6574\u540e \u5f52\u5c5e\u4e8e\u4e0a\u5e02\u516c\u53f8\u80a1\u4e1c\u7684\u51c0\u5229\u6da6-1,234.56-2,345.67")
    group = {3: record(2.8, "a", first), 4: record(2.1, "b", words("2015\u5e74\u534a\u5e74\u5ea6\u62a5\u544a")),
             6: record(error="RuntimeError"), 7: record(2.8, "d", [], retry="ValueError")}
    result = scan.describe(8, group, ["20160630", "20150630"], {3: first, 4: first})
    assert not result["full"] and result["repeated"] == {"3": True, "4": False}
    assert result["retried"] == {"7": "ValueError"} and result["reduced"] == [4]
    assert result["failed"] == {"6": "RuntimeError"} and result["empty"] == [7]
    x, y = result["signals"].values()
    assert x["dated_scope"] == x["dated"] == x["aligned"] == y["aligned"] == [3]
    assert y["period"] == [4] and "dated" not in y and "signed" not in x and "pair" not in x
    row = dict(kind="notice", code="123456", day="20160821", **result,
               uses=[[0, "20160630", "interim"], [1, "20150630", "interim"]])
    stats = scan.counts({"x": row, "y": row})
    assert stats["signals"]["any"] == [2, 8, 1, 2, 2] and stats["signals"]["dated"] == [2, 2, 1, 1, 1]
    assert stats["repeat"] == 4 and stats["same"] == 2


@pytest.mark.parametrize("n,overlap", [(0, {}), (3, {}), (1, {2: []})])
def test_reject_misaligned_image_inputs(n, overlap):
    with pytest.raises(DataQualityError):
        scan.describe(2, {n: record()}, ["20161231"], overlap)


CODE = "600000"
ORG = "historical"


def posting(day="2018-03-12", label="2017\u5e74\u5e74\u5ea6\u62a5\u544a\u6458\u8981", number=1, org=ORG):
    stamp = datetime.fromisoformat(day).replace(tzinfo=timezone(timedelta(hours=8)))
    return [CODE, "finalpage/" + day + "/" + str(number) + ".PDF", label, int(stamp.timestamp() * 1000), 24, org]


def window():
    return {CODE: set(range(issuer.ordinal(issuer.start("20180415")), issuer.ordinal("20180415")))}


def choose(rows, days=None):
    subject = dict(code=CODE, organization=ORG, period="20180331", day="20180415")
    return issuer.select({"q": subject}, days or window(), {CODE: {r[1]: r for r in rows}})


def test_reuse_clips_intervals_and_requires_exact_historical_metadata():
    p = posting()
    days = window()
    days[CODE].difference_update([issuer.ordinal("20180312"), issuer.ordinal("20180414")])
    listings, new = {CODE: {}}, {CODE: {p[1]: p}}
    spans = [["old", CODE, "20160101", "20180317"]]
    assert issuer.extend({CODE: ORG}, days, listings, window(), new, spans) == [[CODE, "20180414", "20180414"]]
    assert listings == new and len(days[CODE]) == 549
    with pytest.raises(DataQualityError):
        choose([p], days)
    for field, value in ((5, "other"), (4, 25)):
        changed = deepcopy(new)
        changed[CODE][p[1]][field] = value
        with pytest.raises(DataQualityError):
            issuer.extend({CODE: ORG}, days, listings, window(), changed, spans)


def test_require_both_prior_period_and_prior_day_and_keep_all_title_warnings():
    good = posting()
    excluded = [posting(day, label, n) for n, (day, label) in enumerate([
        ("2018-04-15", "2017\u5e74\u5e74\u5ea6\u62a5\u544a"), ("2018-04-16", "2017\u5e74\u5e74\u5ea6\u62a5\u544a"),
        ("2017-07-12", "2017\u5e74\u5e74\u5ea6\u62a5\u544a"), ("2016-01-01", "2015\u5e74\u5e74\u5ea6\u62a5\u544a")], 2)]
    records, selected = choose([good, *excluded])
    assert list(selected) == [good[1]] and not records["q"]["warnings"]
    records, selected = choose([good, posting(number=9)])
    assert not selected and records["q"]["warnings"] == [["20171231", "summary", 2]]
    with pytest.raises(DataQualityError):
        choose([posting(org="wrong")])
