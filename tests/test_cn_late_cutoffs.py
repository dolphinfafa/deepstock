"""Reject clock leaks, relisting splices, ambiguous annuals and incomplete retained directories."""
import gzip
from hashlib import sha256
import json

import pytest

from deepstock.data.store import DataQualityError
from scripts import cn_missing_earnings as cases
from scripts import report_cn_late_cutoffs as late

CODE = "000001.SZ"
PATH = "finalpage/2020-06-30/1234.PDF"
AMOUNT = "a" * 64
EARLY = "20200529"
CURRENT = "20200630"
AFTER = "20200731"


def annual(path=PATH, label="2019\u5e74\u5e74\u5ea6\u62a5\u544a"):
    return {path: ["000001", path, label, 1593446400000]}


def information():
    cells = [["current", "20200331", "20200428", AMOUNT, ["1"], None, None],
             ["annual", "20191231", None, None, [], None, None],
             ["interim", "20190331", "20190427", AMOUNT, ["1"], None, None]]
    known = {"1": cells, "joined": cells}
    rows = {(CODE, cut): (dict(code=CODE, cutoff=cut, status="later" if cut < CURRENT else "same_day",
                               history="still_incomplete"), known) for cut in (EARLY, CURRENT)}
    history = [("1", "20190331", "20190427", AMOUNT), ("1", "20200331", "20200428", AMOUNT),
               ("1", "20191231", CURRENT, AMOUNT)]
    return history, rows


def check(extra=(), selected=(EARLY, CURRENT)):
    history, rows = information()
    return late.review(CODE, list(history) + list(extra), [EARLY, CURRENT, AFTER], list(selected),
                       (annual(), annual(PATH.replace("1234", "1255")), {}), rows)


def test_annual_issued_on_the_cutoff_is_only_visible_the_next_month():
    past, future = check()
    assert len(past) == 2 and all(t["annual_absent"] for t in past)
    assert all(v not in row for row in past for v in ("selected", "provider", "visible", "full", "reported"))
    assert future["next_provider"] == future["following"] == future["next_public"] == AFTER
    assert future["selected"][0][2] == CURRENT
    revised, updated = check([("5", late.YEAR, "20200701", "b" * 64)])
    assert revised == past and updated["selected"][0][2] == "20200701"
    equal, _ = check([("5", late.YEAR, AFTER, "b" * 64)])
    assert equal == past


def test_wrong_clock_missing_current_or_competing_version_fails():
    with pytest.raises(DataQualityError, match="Competing"):
        check([("5", late.YEAR, CURRENT, "b" * 64)])
    with pytest.raises(DataQualityError, match="missing income"):
        check(selected=(EARLY,))
    with pytest.raises(DataQualityError, match="missing income"):
        check([("1", late.YEAR, "20200528", AMOUNT)])
    with pytest.raises(DataQualityError):
        late.first_after([CURRENT], CURRENT)
    with pytest.raises(DataQualityError):
        late.first_after([AFTER, CURRENT], EARLY)
    with pytest.raises(DataQualityError):
        late.dates({**annual(), **annual(PATH.replace("1234", "2002"))})


def test_namespaced_full_report_is_preserved_and_summaries_do_not_supply_money():
    title = annual()[PATH][2]
    full = annual()
    summary = annual(PATH.replace("1234", "2222"), title + "\u6458\u8981")
    revised = annual("finalpage/2020-07-28/3344.PDF", "Issuer" + title + "(\u66f4\u6b63\u7248)")
    versions, summaries, others = cases.separate({**full, **summary, **revised})
    assert len(versions) == 2 and summaries == summary and not others
    assert late.dates(versions)["20200728"][-1] == "revised"
    with pytest.raises(DataQualityError):
        cases.separate(summary)
    with pytest.raises(DataQualityError):
        cases.separate({**summary, **revised})


def test_legacy_and_new_page_proofs_require_complete_dated_entries(tmp_path):
    params = dict(stock="000001,ABC", category=cases.ANNUALS, column="szse", isHLtitle="false",
                  pageNum="1", pageSize="30", plate="", seDate="2020-01-01~2020-12-31", searchkey="", secid="",
                  sortName="", sortType="", tabName="fulltext", trade="")
    meta = tmp_path / (cases.pin(params) + ".json")
    row = dict(secCode="000001", adjunctUrl=PATH, announcementTitle=annual()[PATH][2],
               announcementTime=1593446400000, orgId="ABC")
    for total in (1, 2):
        raw = json.dumps(dict(announcements=[row], totalAnnouncement=total)).encode()
        stored = gzip.compress(raw, mtime=0)
        meta.with_name(meta.name + ".gz").write_bytes(stored)
        for legacy in (True, False):
            header = dict(url=cases.API, http=200, params=params, captured="2026-01-01T00:00:00+00:00",
                          received_at="2026-01-01T00:00:00+00:00", sha256=sha256(raw if legacy else stored).hexdigest())
            if total == 1:
                assert cases.annual_page(meta, header, legacy, "ABC")[0] == annual()
            else:
                with pytest.raises(DataQualityError, match="Incomplete"):
                    cases.annual_page(meta, header, legacy, "ABC")
            with pytest.raises(DataQualityError):
                cases.annual_page(meta, dict(header, sha256="bad"), legacy, "ABC")


def test_an_earlier_exchange_lifetime_has_a_hard_upper_limit():
    name = "600087.SH"
    row = dict(code=name, exchange_code=name, cutoff="20140530", history="absent", documentary_sum=AMOUNT)
    state = [name, {"1": [], "joined": []}, {"joined": None}, None]
    doc = dict(published="20140428", period="20131231", code=name, token=AMOUNT,
               citations=[dict(issued="20140428")], anchors=[], source="former_original")
    cases.verify_reference(row, state, {"current": doc})
    with pytest.raises(DataQualityError, match="lifetime"):
        cases.verify_reference(dict(row, cutoff="20140605"), state, {"current": doc})
    with pytest.raises(DataQualityError):
        cases.verify_reference(row, state, {"current": dict(doc, code="601975.SH")})
    with pytest.raises(DataQualityError):
        cases.verify_reference(row, state, {"current": dict(doc, published=row["cutoff"])})
    with pytest.raises(DataQualityError):
        cases.verify_reference(row, state, {"current": dict(doc, source="former_comparative")})

def test_following_cutoff_retains_issuer_title_and_warnings():
    from scripts.report_cn_late_versions import check_day

    _, next_month = check()
    source = dict(code="000001", stamp=CURRENT, period=late.YEAR, label="unmarked",
                  status="direct", value=AMOUNT, pages=[4], warnings=[])
    result = check_day(CODE, next_month, {PATH: source})
    assert result["sole"] and result["aligned"] and not result["changes"]
    assert result["visible"] == [[CURRENT, PATH, "unmarked"]]
    warned = check_day(CODE, next_month, {PATH: dict(source, warnings=["quarter_warning"])})
    assert not warned["aligned"] and warned["checks"]["latest"]["status"] == "quarter_warning"
    unknown = check_day(CODE, next_month, {PATH: dict(source, status="conflict")})
    assert not unknown["aligned"] and unknown["checks"]["exact"]["status"] == "identity"
    with pytest.raises(DataQualityError):
        check_day(CODE, next_month, {PATH: dict(source, code="000002")})
    with pytest.raises(DataQualityError):
        check_day(CODE, dict(next_month, next_public=CURRENT), {PATH: source})


def test_compare_first_and_latest_without_moving_the_report_day():
    from scripts.report_cn_late_versions import check_day

    _, next_month = check()
    later = "20200707"
    path = "finalpage/2020-07-07/5566.PDF"
    amended = dict(next_month, visible=[CURRENT, later], full={**next_month["full"], later: [path, "revised"]})
    first = dict(code="000001", stamp=CURRENT, period=late.YEAR, label="unmarked",
                 status="direct", value=AMOUNT, pages=[4], warnings=[])
    correction = dict(first, stamp=later, label="revised", value="f" * 64)
    result = check_day(CODE, amended, {PATH: first, path: correction})
    assert result["changes"] and not result["aligned"]
    assert result["checks"]["exact"]["status"] == "same"
    assert result["checks"]["latest"]["status"] == "different"
    assert not result["sole"]
