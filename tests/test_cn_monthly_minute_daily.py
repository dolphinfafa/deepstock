import pytest

from deepstock.data.store import DataQualityError

from scripts import cn_monthly_minute_daily as v


NAME = "600039.SH"
DATES = ["20120803", "20120806"]


def example():
    block = dict(symbol=NAME, dates=DATES, request=v.query(NAME, DATES), checks=[["1", "0"]]*2)
    record = dict(request=block["request"], columns=v.FIELDS, sdk_sha256=v.CLIENT, received_at=v.now(), status="0",
                  rows=[["2012-08-03", "sh.600039", "100", "3", "1", "0"],
                        ["2012-08-06", "sh.600039", "200.00", "3", "1", "0"]])
    return record, block


def test_only_status_and_unadjusted_volume():
    doc, block = example()
    assert block["request"]["fields"] == "date,code,volume,adjustflag,tradestatus,isST"
    assert block["request"]["adjustflag"] == "3"
    assert v.verify(doc, block) == {"20120803": ("observed", 100), "20120806": ("observed", 200)}


@pytest.mark.parametrize("index,value", [(0, "2012-08-05"), (0, "20120806"), (1, "sz.600039"),
                                          (2, "200.01"), (2, "-1"), (2, "inf"), (2, "1e6"),
                                          (3, "1"), (4, "0"), (5, "1")])
def test_wrong_row(index, value):
    doc, block = example()
    doc["rows"][1][index] = value
    with pytest.raises(DataQualityError):
        v.verify(doc, block)


def test_missing_zero_blank():
    doc, block = example()
    doc["rows"][0][2], doc["rows"][1][2] = "", "0.0"
    assert list(v.verify(doc, block).values()) == [("empty", None), ("zero", 0)]
    doc["rows"].pop()
    assert v.verify(doc, block)["20120806"] == ("absent", None)


@pytest.mark.parametrize("mutate", ["copy", "reverse", "status", "version", "time"])
def test_bad_receipt(mutate):
    doc, block = example()
    if mutate == "copy":
        doc["rows"][1] = doc["rows"][0]
    if mutate == "reverse":
        doc["rows"].reverse()
    if mutate == "status":
        doc["status"] = "nonzero"
    if mutate == "version":
        doc["sdk_sha256"] = "unverified"
    if mutate == "time":
        doc["received_at"] = "2014-01-01"
    with pytest.raises(DataQualityError):
        v.verify(doc, block)


def test_replay_does_not_request_twice(tmp_path, monkeypatch):
    monkeypatch.setattr(v.shutil, 'disk_usage', lambda path: type('Space', (), {'free': 20*2**30}))
    doc, block = example()
    def once(req):
        doc["received_at"] = v.now()
        return doc
    original = v.read_one(tmp_path, block, once)
    assert v.read_one(tmp_path, block, lambda req: pytest.fail("repeat")) == original
    assert len(list(tmp_path.iterdir())) == 1


def test_preserve_failed_attempt(tmp_path, monkeypatch):
    monkeypatch.setattr(v.shutil, 'disk_usage', lambda path: type('Space', (), {'free': 20*2**30}))
    doc, block = example()
    doc["rows"][0][5] = "1"
    with pytest.raises(DataQualityError):
        v.read_one(tmp_path, block, lambda req: doc)
    assert (tmp_path/"stopped.json").exists()
    with pytest.raises(DataQualityError):
        v.read_one(tmp_path, block, lambda req: pytest.fail("repeated failed capture"))


@pytest.mark.parametrize("q,alt,tag,daily,minute", [
    (100, 100, "full_agree", True, True), (100, 101, "full_agree", False, False),
    (102, 102, "full_differ", False, True), (None, 100, "missing", True, None),
    (102, None, "full_differ", None, None), (99, 100, "full_differ", True, False),
])
def test_three_sources(q, alt, tag, daily, minute):
    raw = dict(day=DATES[0], daily_shares="1E+2", symbol=NAME)
    grid = dict(day=DATES[0], grid="complete")
    if q is not None:
        grid.update(total=v.pin([NAME, DATES[0], q]))
    row = v.compare(raw, grid, ("observed" if alt else "absent", alt))
    assert (row["category"], row["daily"], row["minute"]) == (tag, daily, minute)


def test_staging_checks(tmp_path):
    with pytest.raises(DataQualityError):
        v.collect(tmp_path, first=True, approval=("other", True, 2))
