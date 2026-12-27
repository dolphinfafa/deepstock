"""Keep partial searches, same-day conflicts and coverage gaps distinct."""
from collections import defaultdict
from datetime import datetime, timezone
import gzip
import json

import pytest

from deepstock.data.store import DataQualityError
from scripts.report_cn_other_sources import (
    FISCAL, classify, history_rows, populations, retain, scope, titles, uncovered, unpack,
)

C, P, D = "000030", "20181231", "20190426"
PATH = "finalpage/2019-04-26/1234.PDF"
TITLE = "2018\u5e74\u5e74\u5ea6\u62a5\u544a"


def record(title=TITLE):
    return dict(secCode=C, adjunctUrl=PATH, announcementTitle=title, adjunctSize=1200,
                announcementTime=int(datetime(2019, 4, 26, tzinfo=timezone.utc).timestamp()) * 1000, orgId="z1")


@pytest.mark.parametrize("suffix, outcome", [
    ("", ("report", "unmarked")), ("\uff08\u5df2\u53d6\u6d88\uff09", ("report", "cancelled")),
    ("\uff08\u4fee\u8ba2\u7248\uff09", ("report", "revised")), ("\u6458\u8981", ("excerpt", None)),
    ("\uff08\u82f1\u6587\uff09", ("translation", None)), ("\u7684\u4e13\u9879\u8bf4\u660e", ("related", None)),
])
def test_historical_titles(suffix, outcome):
    assert classify([C, PATH, TITLE + suffix], P) == outcome


def test_issuer_scope_and_open_boundaries():
    key = ["f", C, "org", "20190102", "20190202", FISCAL["1231"], ""]
    pages = {0: dict(key=key, status="complete"), 1: dict(key=key, status="partial"),
             2: dict(key=key[:-1] + ["select"], status="complete")}
    spans = scope(pages)
    assert spans[C, "0331"] == []
    assert uncovered(spans[C, "1231"], P, "20190204") == [["20190101", "20190101"], ["20190203", "20190203"]]
    assert uncovered([("20181201", "20190202"), ("20190203", "20190204")], P, "20190205") == []
    assert uncovered([("20190210", "20190212")], P, "20190103") == [["20190101", "20190102"]]
    assert uncovered([], P, "20190101") == []


def test_changing_or_partial_directory_cannot_certify(tmp_path):
    def page(n, count):
        file = tmp_path / (str(n) + ".gz")
        file.write_bytes(gzip.compress(json.dumps(dict(totalAnnouncement=count, announcements=[record()])).encode()))
        return file, str(n), "sha"

    key = ("f", C, "z1", D, D, "", "")
    pages = {1: page(1, 3)}
    assert unpack(key, pages)[1]["status"] == "partial"
    pages[2] = page(2, 2)
    assert unpack(key, pages)[1]["status"] == "changing"
    pages[1] = page(1, 2)
    with pytest.raises(DataQualityError, match="Overlapping"):
        unpack(key, pages)


def test_earlier_and_current_metadata_must_agree():
    papers = {}
    windows = {C: {P: "20190427"}}
    retain(papers, {C: {P: D}}, record(), "equal")
    assert not papers
    retain(papers, windows, record(), "first")
    retain(papers, windows, record(), "older")
    assert papers[PATH][1] == ["first", "older"]
    assert titles(windows, papers)[0][C, P] == [[D, PATH, "unmarked", 1200]]
    with pytest.raises(DataQualityError, match="Conflicting"):
        retain(papers, windows, record(TITLE + "\uff08\u5df2\u53d6\u6d88\uff09"), "current")


def test_record_link_and_visible_version_checks():
    term = dict(role="annual", issuer=C, period=P, publication=D, amount="a", missing=True,
                copies=[dict(path=PATH, source="digest")])
    row = dict(code=C+".SZ", cutoff="20190701", category="other", normal=False, sign_review=None,
               terms={"annual": term})
    versions = {(C, P): [[D, PATH, "cancelled", 123], ["20190701", "new", "revised", 234]]}
    rows = history_rows([row], versions, defaultdict(list), {PATH: ["digest"]}, defaultdict(list))
    assert rows[0]["terms"]["annual"]["series"] == [PATH]
    with pytest.raises(DataQualityError, match="Unaccounted"):
        history_rows([row], versions, defaultdict(list), {PATH: ["wrong"]}, defaultdict(list))
    with pytest.raises(DataQualityError, match="amount"):
        populations([row, dict(row, terms={"annual": dict(term, amount="b")})])
