from scripts import report_cn_advanced_readings as reads


def test_notices_cannot_supply_a_full_report_period_or_value():
    article = dict(source="digest", pages=dict(pdfium=["one"], pypdf=["two"]), issues=dict(pypdf=[], pdfium=[]))
    output = reads.reader({"digest"})(article, "000755", "20161231", "proof")
    assert output["complete"] and output["status"] == "notice"
    assert not output["common"] and not output["name"]
    assert reads.notice("finalpage/2017-11-21/1204154065.PDF")
    assert not reads.notice("finalpage/2017-11-21/91204154065.PDF")
    assert reads.summary({"one": output})["full"] == 0
    article["pages"]["pypdf"].append("three")
    assert not reads.reader({"digest"})(article, "000755", "20161231", "proof")["complete"]


def test_fiscal_reader_is_chosen_by_period_only(monkeypatch):
    monkeypatch.setattr(reads, "annual", lambda *_: "annual")
    monkeypatch.setattr(reads, "interim", lambda *_: "interim")
    fields = reads.reader(set())
    for stamp in ("20180331", "20180630", "20180930"):
        assert fields(dict(source="digest"), "000001", stamp, "proof") == "interim"
    assert fields(dict(source="digest"), "000001", "20181231", "proof") == "annual"


def test_missing_and_inconsistent_shared_fields_are_separate():
    record = dict(common=[["page"]], conflict=[True], status="name_only", complete=True,
                  pages=30, period="20170930")
    summary = reads.summary({"one": record, "two": dict(record, common=[], conflict=[False], complete=False)})
    assert summary["conflicting"] == summary["issues"] == summary["shared"] == 1
    assert summary["pages"] == 60 and summary["periods"] == {"0930": 2}
