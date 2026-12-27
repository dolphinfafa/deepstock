"""Evidence for a change of fiscal period must not be obtained from the later calculation."""
from datetime import datetime, timedelta, timezone

import pytest

from deepstock.data.store import DataQualityError, write_json
from scripts import capture_cn_advanced_documents as old
from scripts import capture_cn_preceding_documents as files
from scripts import cn_preceding_directory as directory
from scripts import cn_preceding_reports as dated
from scripts import report_cn_preceding_readings as native

CODE = "000001.SZ"
DATE = "20200430"
AMOUNT = "a" * 64


def cohort(gap=False, *, release="20200420", source="1"):
    annual = ["current", "20191231", release, AMOUNT, [source]]
    version = [CODE, {"1": [annual], "joined": [["current", "20200331"]]}, {"1": AMOUNT}, []]
    if gap:
        version[1]["1"] = [["current", "20190930", "20191020", AMOUNT, [source]],
                           ["annual", "20181231", None, None, []],
                           ["interim", "20180930", "20181020", AMOUNT, ["1"]]]
        version[2]["1"] = None
    tag = "new_period_addition" if gap else "paired"
    key = directory.pin(version)
    return [[CODE, DATE, tag, key]], {key: version}


def paper(batch, day, title, n):
    at = datetime.strptime(day, "%Y%m%d").replace(tzinfo=timezone(timedelta(hours=8)))
    path = f"finalpage/{at.date().isoformat()}/{n}.PDF"
    batch[CODE[:6]][path] = [CODE[:6], path, title, int(at.timestamp()) * 1000, 522, "A"]
    return path


def test_historical_dates_keep_null_roles_and_no_borrowing():
    rows, versions = cohort(True)
    terms, missing = directory.old_side(rows, versions)
    assert len(terms) == 2 and missing == {"annual": 1}
    result = dated.all_dates(rows, versions, terms, {CODE[:6]: {}})
    assert result["groups"] == {"missing_value": 1}
    assert result["records"][0][-1]["annual"] == ["20181231", None, None, "missing_value", []]
    assert result["states"] == {"absent": 2} and not result["titles"]


def test_original_discards_later_periods_and_versions_on_cutoff():
    rows, versions = cohort()
    terms, missing = directory.old_side(rows, versions)
    batch = {CODE[:6]: {}}
    base = paper(batch, "20200420", "2019\u5e74\u5e74\u5ea6\u62a5\u544a", 1)
    paper(batch, "20200429", "2020\u5e74\u7b2c\u4e00\u5b63\u5ea6\u62a5\u544a", 2)
    paper(batch, "20200420", "2019\u5e74\u5e74\u5ea6\u62a5\u544a\u6458\u8981", 3)
    paper(batch, DATE, "2019\u5e74\u5e74\u5ea6\u62a5\u544a(\u4fee\u8ba2\u7248)", 4)
    original = dated.all_dates(rows, versions, terms, batch)
    assert not missing and original["groups"] == {"all_sole": 1}
    assert original["at_cutoff"] == {"current": 1} and set(original["titles"]) == {base}
    changed = paper(batch, "20200428", "2019\u5e74\u5e74\u5ea6\u62a5\u544a(\u4fee\u8ba2\u7248)", 5)
    review = dated.all_dates(rows, versions, terms, batch)
    assert review["groups"] == {"versions": 1} and review["states"] == {"newer": 1}
    assert set(review["titles"]) == {base, changed}
    rows, versions = cohort(release="20200429")
    terms, _ = directory.old_side(rows, versions)
    assert dated.all_dates(rows, versions, terms, batch)["groups"] == {"no_exact": 1}


def test_unverified_origin_timestamps_and_changed_state_are_rejected():
    for kwargs in (dict(source="4"), dict(release=DATE), dict(release="20191231")):
        with pytest.raises(DataQualityError):
            directory.old_side(*cohort(**kwargs))
    rows, versions = cohort()
    versions[rows[0][-1]][2]["1"] = None
    with pytest.raises(DataQualityError):
        directory.old_side(rows, versions)


def test_no_fetch_from_old_stores_and_no_rewrite_after_sealing(tmp_path, monkeypatch):
    path = "finalpage/2020-04-20/123.PDF"
    rows = {path: ["20191231", "000001", 3]}
    root = tmp_path / files.EARLIER
    for group in ("server", "additional"):
        monkeypatch.setitem(files.INVENTORY, group, (1, 3, files.pin(rows)))
        write_json(root / (group + ".json"), rows)
    with pytest.raises(DataQualityError, match="No requests"):
        files.verify(tmp_path, "server", fetch=True)
    with pytest.raises(DataQualityError):
        files.verify(tmp_path, "shared")
    with pytest.raises(DataQualityError, match="Incomplete"):
        files.verify(tmp_path, "additional")
    write_json(root / "additional-receipts.json", {})
    with pytest.raises(DataQualityError, match="Incomplete"):
        files.verify(tmp_path, "additional", fetch=True)
    monkeypatch.setattr(old, "resolve", lambda *args: (None, AMOUNT))
    with pytest.raises(DataQualityError, match="Already held"):
        files.verify(tmp_path, "additional", fetch=True)
    with pytest.raises(DataQualityError):
        files.provision({}, {})


def test_incomplete_text_never_supplies_physical_evidence(monkeypatch):
    monkeypatch.setattr(native, "reader", lambda _: lambda *args: dict(complete=False))
    assert native.fields({}, CODE, "20191231", AMOUNT) == dict(complete=False, physical=None)
