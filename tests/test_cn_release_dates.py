"""Check the annual reporting clock and fail closed on an altered directory."""
from datetime import datetime, timedelta, timezone
import gzip
import json

import pytest

from deepstock.data.store import DataQualityError, digest
from scripts import cn_issuer_directory as directory
from scripts import report_cn_release_dates as release


def item(day, title, name="1.PDF", code="000001"):
    stamp = datetime.fromisoformat(day).replace(tzinfo=timezone(timedelta(hours=8)))
    return [code, "finalpage/" + day + "/" + name, title, int(stamp.timestamp() * 1000)]


def test_signed_publication_day_beats_a_later_replacement():
    first = item("2020-06-30", "2019\u5e74\u5e74\u5ea6\u62a5\u544a\uff08\u5df2\u53d6\u6d88\uff09")
    update = item("2020-07-07", "2019\u5e74\u5e74\u5ea6\u62a5\u544a\uff08\u66f4\u65b0\u540e\uff09")
    summary = item("2020-06-30", "2019\u5e74\u5e74\u5ea6\u62a5\u544a\u6458\u8981", name="2.PDF")
    preview = item("2020-04-25", "2019\u5e74\u5e74\u5ea6\u4e1a\u7ee9\u9884\u544a")
    rows = [preview, update, first, summary]
    initial, evidence = release.annual_dates("000001", "20200630", ["20200529", "20200630"], rows)
    assert initial == "20200630" and evidence == [update, first, summary]
    for changed in [rows[:3], [summary, update], [preview, first, update]]:
        with pytest.raises(DataQualityError):
            release.annual_dates("000001", "20200630", ["20200630"], changed)
    with pytest.raises(DataQualityError):
        release.annual_dates("000001", "20200630", ["20200731"], rows)


def test_grouped_same_day_directory_preserves_issuer_and_stops_on_corruption(tmp_path):
    root = tmp_path / "directory"
    root.mkdir()
    args = dict(category="annual", column="szse", isHLtitle="false", pageNum="1", pageSize="30",
                plate="", seDate="2020-06-30~2020-06-30", searchkey="", secid="", sortName="", sortType="",
                stock="", tabName="fulltext", trade="")
    path = root / (directory.pin(args) + ".json.gz")
    row = item("2020-06-30", "2019\u5e74\u5e74\u5ea6\u62a5\u544a")
    record = dict(zip(["secCode", "adjunctUrl", "announcementTitle", "announcementTime"], row, strict=True))
    record.update(orgId="company", adjunctSize=13)
    body = json.dumps(dict(totalAnnouncement=1, announcements=[record])).encode()
    path.write_bytes(gzip.compress(body))
    meta = path.with_suffix("")
    meta.write_text(json.dumps(dict(url=directory.API, params=args, http=200, sha256=digest(path))))
    catalog = directory.catalog(tmp_path)
    assert directory.inspect(catalog, "", "20200630", "20200630", "annual")[0] == [[*row, 13, "company"]]
    with pytest.raises(DataQualityError):
        directory.inspect(catalog, "", "20200629", "20200630", "annual")
    path.write_bytes(gzip.compress(body + b" "))
    with pytest.raises(DataQualityError):
        directory.inspect(catalog, "", "20200630", "20200630", "annual")
    with pytest.raises(DataQualityError):
        directory.catalog(tmp_path)


def test_indicator_scripts_can_never_be_used_as_reports():
    code = item("2014-06-24", "2013\u5e74\u5e74\u5ea6\u4e3b\u8981\u8d22\u52a1\u6307\u6807", "cninfo123.js")
    assert directory.metadata(code)
    assert not directory.metadata(item("2014-06-24", "2013\u5e74\u5e74\u5ea6\u62a5\u544a"))
    with pytest.raises(DataQualityError):
        directory.metadata(item("2014-06-24", "2013\u5e74\u5e74\u5ea6\u62a5\u544a", "cninfo123.js"))
    with pytest.raises(DataQualityError):
        directory.metadata([*code[:3], code[3] + 86400000])
