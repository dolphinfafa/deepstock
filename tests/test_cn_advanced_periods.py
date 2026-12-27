from datetime import datetime, timedelta, timezone

import pytest

from deepstock.data.store import DataQualityError
from scripts import cn_advanced_directory as directory
from scripts import report_cn_advanced_periods as audit


def event(stamp="20190420", number="100", org="A1", symbol="000001"):
    instant = datetime.strptime(stamp, "%Y%m%d").replace(tzinfo=timezone(timedelta(hours=8)))
    path = "finalpage/" + instant.date().isoformat() + "/" + number + ".PDF"
    return dict(secCode=symbol, orgId=org, secName="Old", announcementTitle="Annual", adjunctUrl=path,
                announcementTime=int(instant.timestamp()) * 1000, adjunctSize=1343)


def test_exact_search_requires_the_name_code_day_and_dated_pdf():
    def identity(rows):
        return directory.identify(rows, "000001", "Old", "20190420")

    assert identity([event(), event(number="101")]) == "A1"
    assert identity([event(symbol="000002"), dict(event(), secName="New")]) is None
    assert identity([dict(event(), adjunctUrl="indicator.js")]) is None
    assert identity([dict(event(), adjunctUrl="finalpage/2019-04-19/100.PDF")]) is None
    with pytest.raises(DataQualityError, match="Competing"):
        identity([event(), event(org="A2")])
    with pytest.raises(DataQualityError, match="outside"):
        identity([event("20190421")])


def test_calendar_precision_and_multi_page_search(monkeypatch):
    rows = [event(number=str(i + 1)) for i in range(37)]

    def read(_, args, __):
        assert args["stock"] == "" and args["searchkey"] == "Old" and args["seDate"] == "2019-04-20~2019-04-20"
        pos = 30 * (int(args["pageNum"]) - 1)
        return dict(totalAnnouncement=37, announcements=rows[pos:pos + 30]), "receipt"

    monkeypatch.setattr(directory, "read_page", read)
    proofs = {}
    assert directory.search(None, "000001", "Old", "20190420", proofs, None) == "A1"
    assert len(proofs) == 2
    rows[-1] = rows[0]
    with pytest.raises(DataQualityError, match="Repeated"):
        directory.search(None, "000001", "Old", "20190420", {}, None)
    rows.pop()
    with pytest.raises(DataQualityError, match="Incomplete"):
        directory.search(None, "000001", "Old", "20190420", {}, None)


def test_historical_name_excludes_late_or_not_yet_effective_names():
    row = dict(start_date="20150501", end_date="20190424", ann_date=None, name="Old")
    future = dict(start_date="20190425", end_date=None, ann_date="20190423", name="New")
    assert directory.active([row, future], "20190424") == "Old"
    assert directory.active([row, future], "20190425") == "New"
    assert directory.active([dict(row, ann_date="20190424")], "20190424") is None
    assert directory.active([row, dict(row, name="Ambiguous")], "20190424") is None


def test_intervals_keep_exact_union_including_leap_day():
    roll = {("A", "20191231", "20200227", "x"): [["20200228"], ["20200303"]],
            ("A", "20200331", "20200402", "y"): [["20200405"]],
            ("B", "20191231", "20200101", "z"): [["20200103"]]}
    spans = directory.coverage(roll)
    assert directory.ranges(spans["A"]) == [("20200101", "20200303"), ("20200401", "20200405")]
    assert directory.ranges(spans["B"]) == [("20200101", "20200103")]
    spans["A"].remove(directory.ordinal("20200229"))
    assert directory.ranges(spans["A"])[1] == ("20200301", "20200303")
    assert directory.ranges(set()) == []


def test_papers_are_scoped_and_cannot_change_in_overlapping_coverage():
    papers = {}
    path = event()["adjunctUrl"]
    row = ["000001", path, "Title", 100, 10, "A1"]
    wanted = {directory.ordinal("20190420")}
    directory.add([row], "000001", "A1", set(), papers)
    assert not papers
    directory.add([row] * 2, "000001", "A1", wanted, papers)
    assert papers == {path: row}
    with pytest.raises(DataQualityError, match="Different versions"):
        directory.add([[*row[:4], 11, "A1"]], "000001", "A1", wanted, papers)
    with pytest.raises(DataQualityError, match="Wrong historical"):
        directory.add([row], "000001", "A2", wanted, papers)


def source(gap=False):
    token = "a" * 64
    cells = [["current", "20200331", "20200423", token, ["5"]],
             ["annual", "20191231", None if gap else "20200422", None if gap else token, ["1"]],
             ["interim", "20190331", "20190419", token, ["1"]]]
    ref = ["000001.SZ", {"joined": cells, "1": [["current", "20191231"]]}, {}, None]
    label = "new_gap" if gap else "advanced_period"
    return dict(records=[[ref[0], "20200430", label, False, directory.pin(ref)]],
                versions={directory.pin(ref): ref})


def test_null_annual_keeps_the_month_but_cannot_supply_a_query():
    data = source(True)
    cases, roll = directory.group(data)
    assert len(cases) == 1 and len(roll) == 2 and all(k[1] != "20191231" for k in roll)
    data["records"][0][2] = "advanced_period"
    with pytest.raises(DataQualityError, match="missing component"):
        directory.group(data)
    data = source()
    data["records"].append(data["records"][0])
    with pytest.raises(DataQualityError, match="advance"):
        directory.group(data)


def test_cutoff_and_tampered_pointer():
    data = source()
    data["records"][0][1] = "20200423"
    with pytest.raises(DataQualityError, match="release date"):
        directory.group(data)
    next(iter(data["versions"].values()))[0] = "000002.SZ"
    with pytest.raises(DataQualityError, match="Changed fiscal"):
        directory.group(data)


@pytest.mark.parametrize("marks, expected", [
    ("", "absent"), ("12", "before"), ("4", "after"), ("15", "between"),
    ("3", "sole"), ("13", "earlier"), ("34", "newer"), ("33", "multiple")])
def test_only_visible_releases_count_toward_each_decision(marks, expected):
    sequence = [["2020042" + n, str(i), "unmarked", 100] for i, n in enumerate(marks + "67")]
    observed, evidence = audit.relative(sequence, "20200423", "20200426")
    assert observed == expected and evidence == sequence[:-2]
    assert audit.relative(sequence[:-2], "20200423", "20200426") == (observed, evidence)


@pytest.mark.parametrize("kind", ["cancelled", "revised", "qualified"])
def test_same_day_caution_has_priority_and_repeats_are_blocked(kind):
    row = ["20200423", "100", kind, 4]
    assert audit.relative([row], "20200423", "20200425")[0] == kind
    with pytest.raises(DataQualityError, match="chronological"):
        audit.relative([row, row], "20200423", "20200425")


def test_selected_document_calendar_excludes_future_disclosures_and_summaries():
    original = source()
    rows, roll = directory.group(original)
    papers = {"000001": {}}

    def add(stamp, title, number):
        raw = event(stamp, str(number))
        path = raw["adjunctUrl"]
        papers["000001"][path] = ["000001", path, title, raw["announcementTime"], 870, "A"]

    add("20200423", "2020\u5e74\u7b2c\u4e00\u5b63\u5ea6\u62a5\u544a", 1)
    add("20200422", "2019\u5e74\u5e74\u5ea6\u62a5\u544a", 2)
    add("20190419", "2019\u5e74\u7b2c\u4e00\u5b63\u5ea6\u62a5\u544a", 3)
    add("20200423", "2020\u5e74\u7b2c\u4e00\u5b63\u5ea6\u62a5\u544a\u6458\u8981", 4)
    add("20200430", "2020\u5e74\u7b2c\u4e00\u5b63\u5ea6\u62a5\u544a(\u4fee\u8ba2\u7248)", 5)
    report = audit.compare(rows, roll, papers)
    assert report["cases"] == {"all_sole": 1} and report["equal"]["current"] == 1
    assert len(report["titles"]) == 3
    add("20200428", "2020\u5e74\u7b2c\u4e00\u5b63\u5ea6\u62a5\u544a(\u4fee\u8ba2\u7248)", 6)
    later = audit.compare(rows, roll, papers)
    assert later["cases"] == {"versions": 1} and later["current"] == {"newer": 1}
    assert later["tags"] == {"unmarked": 3, "revised": 1}
    gap = audit.compare(*directory.group(source(True)), papers)
    assert gap["cases"] == {"missing_annual": 1} and len(gap["titles"]) == 3

def test_reuse_archived_intervals_from_multiple_roots_preserves_uncovered_days(tmp_path, monkeypatch):
    def catalog(root):
        first = "2018-04-19" if root.name == "first" else "2018-04-20"
        return {("000001", first + "~2018-04-20", directory.CATEGORIES): {1: [{}, "A1"]}}

    def inspect(_, code, first, last, category):
        return [], {first: "digest"}

    times = {directory.ordinal("20180418") + k for k in range(4)}
    monkeypatch.setattr(directory, "catalog", catalog)
    monkeypatch.setattr(directory, "inspect", inspect)
    gaps, papers, spans, hashes = directory.reuse(tmp_path, {"000001": times}, {"000001": "A1"},
                                                  trees=("first", "next"))
    assert gaps == [("000001", "20180418", "20180418"), ("000001", "20180421", "20180421")]
    assert spans == [["000001", "20180419", "20180420", "first"]]
    assert hashes == {"20180419": "digest"} and papers == {"000001": {}} and len(times) == 4
