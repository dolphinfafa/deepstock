"""Check issuer windows, retained path controls and the complete physical interval denominator."""
from copy import deepcopy
from datetime import datetime, timedelta, timezone
import json
from types import SimpleNamespace

import pytest

from deepstock.data.store import DataQualityError
from scripts import capture_cn_issuer_covers as capture
from scripts import cn_comparative_issuer as identity
from scripts import prepare_cn_issuer_covers as prepare
from scripts import report_cn_unshared_geometry as geometry
from scripts import report_cn_unshared_pages as pages


CODE = "600001"
NAME = "historical-company"
SUBJECT = dict(code=CODE, organization=NAME, period="20190630", day="20190828")
PATH = "finalpage/2019-04-15/12345.PDF"


def source(n=1, date="2019-04-15", title="2018\u5e74\u5e74\u5ea6\u62a5\u544a", org=NAME):
    stamp = datetime.fromisoformat(date).replace(tzinfo=timezone(timedelta(hours=8)))
    return [CODE, f"finalpage/{date}/{n}.PDF", title, int(stamp.timestamp() * 1000), 100, org]


def window():
    return {CODE: set(range(identity.ordinal(identity.start(SUBJECT["day"])), identity.ordinal(SUBJECT["day"])))}


def test_keep_only_missing_days_in_target_windows():
    row = source()
    wanted = {CODE: set(range(identity.ordinal("20190413"), identity.ordinal("20190418")))}
    days, found = {CODE: set()}, {CODE: {}}
    gaps = identity.extend({CODE: NAME}, days, found, wanted, {CODE: {row[1]: row}},
                           [("retained", CODE, "20190414", "20190415")])
    assert gaps == [[CODE, "20190413", "20190413"], [CODE, "20190416", "20190417"]]
    assert found[CODE][row[1]] == row
    with pytest.raises(DataQualityError):
        identity.extend({CODE: NAME}, days, found, wanted, {CODE: {row[1]: source(org="other")}}, [])


def test_select_only_earlier_period_and_earlier_publications():
    entries = [source(), source(2, title="2018\u5e74\u5e74\u5ea6\u62a5\u544a\u6458\u8981"), source(3, date="2019-08-28"),
               source(4, date="2019-08-20", title="2019\u5e74\u534a\u5e74\u5ea6\u62a5\u544a"), source(5, date="2019-08-29")]
    plan, selected = identity.select({"subject": SUBJECT}, window(), {CODE: {v[1]: v for v in entries}})
    assert set(selected) == {r[1] for r in entries[:2]}
    assert not plan["subject"]["warnings"]
    assert {v["role"] for v in selected.values()} == {"summary", "full"}


def test_ambiguous_earlier_title_retains_warning():
    entries = [source(), source(2, title="2018\u5e74\u5e74\u5ea6\u62a5\u544a\u4fee\u8ba2\u7a3f")]
    plan, selected = identity.select({"subject": SUBJECT}, window(), {CODE: {v[1]: v for v in entries}})
    assert not selected and plan["subject"]["warnings"] == [["20181231", "full", 2]]


def test_refuse_partial_window_and_changed_organization():
    days, other = window(), source(org="other")
    assert len(days[CODE]) == 550
    days[CODE].pop()
    for coverage in (days, window()):
        with pytest.raises(DataQualityError):
            identity.select({"subject": SUBJECT}, coverage, {CODE: {other[1]: other}})


@pytest.mark.parametrize("method,endpoint,space", [("GET", identity.API, 10**14), ("POST", "foreign", 10**14),
                                                    ("POST", identity.API, 12 * 2**30)])
def test_request_guards(monkeypatch, tmp_path, method, endpoint, space):
    monkeypatch.setattr(identity.shutil, "disk_usage", lambda _: SimpleNamespace(free=space))
    with pytest.raises(DataQualityError):
        identity.request_budget(tmp_path)(SimpleNamespace(method=method, url=endpoint))


def test_existing_responses_count_towards_limit(monkeypatch, tmp_path):
    monkeypatch.setattr(identity.shutil, "disk_usage", lambda _: SimpleNamespace(free=10**14))
    monkeypatch.setattr(identity, "MAX_PAGES", 2)
    (tmp_path / "directory").mkdir()
    (tmp_path / "directory" / "prior.json.gz").write_bytes(b"")
    check = identity.request_budget(tmp_path)
    req = SimpleNamespace(method="POST", url=identity.API)
    check(req)
    with pytest.raises(DataQualityError):
        check(req)


def test_one_pass_immutable_manifest_and_budget(tmp_path, monkeypatch):
    top = tmp_path / identity.AREA
    top.mkdir()
    rows = {PATH: ["20181231", CODE, 10]}
    prepare.freeze(top, "additional", rows)
    prepare.freeze(top, "additional", rows)
    bad = {PATH: ["20180630", CODE, 10]}
    with pytest.raises(DataQualityError):
        prepare.freeze(top, "additional", bad)
    assert json.loads((top / "additional.json").read_bytes()) == rows
    monkeypatch.setitem(capture.MANIFESTS, "additional", prepare.inventory(rows))
    assert capture.allowance(rows, {}) == 3 * 2**30 and capture.manifest(tmp_path, "additional") == rows
    with pytest.raises(DataQualityError):
        capture.allowance(rows, {"outside": 1})
    with pytest.raises(DataQualityError):
        capture.allowance(bad, {})


@pytest.mark.parametrize("period", ["20190331", "20190630", "20110930", "20081231"])
def test_only_prior_annual_and_half_year_covers(period):
    with pytest.raises(DataQualityError):
        prepare.inventory({PATH: [period, CODE, 10]})


@pytest.mark.parametrize("group", ["shared", "previous", "server"])
def test_no_new_calls_for_historical_covers(group, tmp_path):
    with pytest.raises(DataQualityError):
        capture.ledger(tmp_path, group, fetch=True)


def test_guard_against_saving_empty_reading(tmp_path):
    with pytest.raises(DataQualityError):
        capture.report(tmp_path, "additional", save=True)


def test_scope_and_publication_labels_can_overlap():
    row = pages.lookup(["\u5408\u5e76\u5229\u6da6\u88682018\u5e741\u20149\u6708\u5355\u4f4d\uff1a\u5143\u5e01\u79cd\uff1a\u4eba\u6c11\u5e01", "",
                        "\u5f52\u5c5e\u4e8e\u6bcd\u516c\u53f8\u80a1\u4e1c\u7684\u51c0\u5229\u6da6 \u5c11\u6570\u80a1\u4e1c\u635f\u76ca", "\u6bcd\u516c\u53f8\u5229\u6da6\u8868", "\u5f52\u5c5e\u4e8e\u6bcd\u516c\u53f8\u6240\u6709\u8005\u7684\u51c0\u5229\u6da6"])
    assert row["group"] == row["unit"] == row["interim"] == row["currency"] == [1]
    assert row["standalone"] == [4] and row["minority"] == [3] and row["empty"] == [2]
    assert row["parent"] == [3, 5] and row["intervals"] == [[1, 3]]
    assert row["early"] == [3]
    extra = pages.lookup([""] * 13 + ["\u5f52\u5c5e\u4e8e\u516c\u53f8\u80a1\u4e1c\u7684\u51c0\u5229\u6da6"])
    assert extra["shareholder"] == [14] and not extra["early"]


def test_only_shared_endpoints_retain_intermediate_pages():
    one = pages.lookup(["\u5408\u5e76\u5229\u6da6\u8868", "\u5408\u5e76\u5229\u6da6\u8868", "", "\u5f52\u5c5e\u4e8e\u6bcd\u516c\u53f8\u6240\u6709\u8005\u7684\u51c0\u5229\u6da6"])
    two = pages.lookup(["", "\u5408\u5e76\u5229\u6da6\u8868", "", "\u5f52\u5c5e\u4e8e\u6bcd\u516c\u53f8\u6240\u6709\u8005\u7684\u51c0\u5229\u6da6"])
    result = pages.common(one, two)
    assert result["shared"]["intervals"] == [[2, 4]] and result["pages"] == [2, 3, 4]
    assert "intervals" in result["one_reader"]
    record = dict(result, complete=True, length=4)
    assert geometry.scheduled(record) == [2, 3, 4]
    assert geometry.scheduled(dict(complete=False)) == []
    for mutation in (dict(pages=[2, 4]), dict(length=3), dict(complete=False)):
        with pytest.raises(DataQualityError):
            geometry.scheduled(dict(record, **mutation))
    corrupt = deepcopy(record)
    corrupt["shared"]["intervals"] = [[1, 4]]
    with pytest.raises(DataQualityError):
        geometry.scheduled(corrupt)


def test_competing_values_and_physical_reader_changes():
    initial = dict(period="20181231", pages=20, complete=True, physical=None, common=[])
    assert pages.missing(initial)
    initial["common"].append([6, "prior", "a" * 64])
    assert not pages.missing(initial)
    initial["physical"] = dict(common=[[16, "other", "b" * 64, None]])
    assert pages.missing(initial)
    shared = pages.lookup(["\u5408\u5e76\u5229\u6da6\u8868\u5f52\u5c5e\u4e8e\u6bcd\u516c\u53f8\u6240\u6709\u8005\u7684\u51c0\u5229\u6da6"])
    record = dict(pages.common(shared, shared), complete=True, length=1)
    page = {k: [] for k in geometry.READERS}
    empty = geometry.describe(record, {1: page})
    assert empty["data"][0][-1] == [0, 0]
    page[geometry.READERS[0]].append([100, 100, "1"])
    assert geometry.describe(record, {1: page}) != empty
    with pytest.raises(DataQualityError):
        geometry.describe(record, {})


@pytest.mark.parametrize("parts,part,save", [(0, 0, False), (5, 0, False), (True, 0, False), (2, 2, False),
                                            (2, -1, False), (2, 1, True), (2, False, False)])
def test_partial_intervals_cannot_replace_complete_reading(tmp_path, parts, part, save):
    with pytest.raises(DataQualityError):
        geometry.report(tmp_path, "previous", "", tmp_path, parts=parts, part=part, save=save)
