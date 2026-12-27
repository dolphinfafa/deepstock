"""Synthetic controls for long PDFs, empty text, OCR receipts and shared page locators."""
import pytest

from deepstock.data.store import DataQualityError
from scripts import capture_cn_lead_images as image
from scripts import report_cn_lead_inventory as population
from scripts import report_cn_lead_locations as find
from scripts import report_cn_lead_long as long


def test_preserve_all_five_refusals_and_bounds():
    assert len(long.LONG) == 5 and long.pin(long.LONG) == long.LENGTHS
    assert sum(v[1] for v in long.LONG.values()) == 3760
    assert sum(len(long.ranges(v[1])) for v in long.LONG.values()) == 31
    for _, n, category, flag in long.LONG.values():
        blocks = long.ranges(n)
        assert category == "offering" and all(1 <= b - a <= 128 for a, b in blocks)
        assert [j for a, b in blocks for j in range(a, b)] == list(range(n))


@pytest.mark.parametrize("bad", [False, 600, -1, 1119, 601.0])
def test_no_open_ended_block_reader(bad):
    with pytest.raises(DataQualityError):
        long.ranges(bad)


def test_earlier_failures_and_new_page_errors_cannot_be_erased():
    entry = next(iter(long.LONG.values()))
    native = dict(source=entry[0], readers=long.VERSIONS, pages={k: [] for k in long.ENGINES},
                  issues={k: [[0, "DataQualityError"]] for k in long.ENGINES})
    item = dict(initial=long.pin(native), lengths=long.LENGTHS, readers=long.VERSIONS, source=entry[0],
                pages={k: [""] * entry[1] for k in long.ENGINES}, issues={"pdfium": [], "pypdf": [[3, "Error"]]})
    assert long.inspect(item, native, entry)[1] == long.pin(item)
    for field, v in (("issues", {"pdfium": [], "pypdf": [[entry[1] + 1, "Error"]]}), ("initial", ""),
                     ("pages", {k: [""] * (entry[1] - 1) for k in long.ENGINES})):
        with pytest.raises(DataQualityError):
            long.inspect(dict(item, **{field: v}), native, entry)
    native["issues"]["pdfium"].clear()
    with pytest.raises(DataQualityError):
        long.original(native, entry)


def test_empty_image_packet_is_distinct_from_unreadable_image(tmp_path):
    ref = ["previous", "file", "f" * 64, 13, 2, ["reader", 2.8]]
    blank = image.record(2.8, "a" * 64, [])
    parsed, key = image.receipt(tmp_path, ref, blank)
    assert not parsed["words"] and not parsed["error"]
    assert image.receipt(tmp_path, ref) == (parsed, key)
    with pytest.raises(DataQualityError):
        image.receipt(tmp_path, ref, image.record(error="Failure"))
    with pytest.raises(FileNotFoundError):
        image.receipt(tmp_path, ref[:-2] + [3, ref[-1]])
    for item in (dict(blank, error="Failure", words=[[[0, 0, 0, 1, "value"]]]),
                 dict(blank, words=[[[2, "value"]]]), dict(blank, image=None)):
        body = dict(ref=ref, result=item)
        with pytest.raises(DataQualityError):
            image.verify(dict(proof=image.pin(body), data=body), ref)


def test_crossed_receipt_or_changed_page_fails():
    data = dict(ref=["server", "path"], result=image.record(240, "1" * 64, [[[1, 2, 3, 4, 50, "x"]]]))
    proof = image.pin(data)
    assert image.verify(dict(proof=proof, data=data), data["ref"])[1] == proof
    with pytest.raises(DataQualityError):
        image.verify(dict(proof=proof, data=data), ["server", "other"])
    data["result"]["words"][0][0][5] = "y"
    with pytest.raises(DataQualityError):
        image.verify(dict(proof=proof, data=data), data["ref"])


def test_desktop_retry_retains_original_failure_and_every_page(monkeypatch):
    class Page:
        def close(self):
            pass

    monkeypatch.setattr(image, "image", lambda page: (2.8, "b" * 64, page))
    pages = [Page(), Page()]

    def fail_batch(frames):
        if len(frames) > 1:
            raise RuntimeError()
        if frames[0] == pages[1]:
            raise ValueError()
        return [[[[0, 0, 0, 0, "x"]]]]

    monkeypatch.setattr(image, "windows", fail_batch)
    results = image.desktop(pages, [1, 2, 3])
    assert results[1]["words"] and results[1]["retry"] == "RuntimeError"
    assert results[2]["retry"] == "RuntimeError" and results[2]["error"] == "ValueError"
    assert results[3]["error"] == "IndexError" and not results[3]["words"]


def test_fiscal_locator_separates_explicit_date_from_period_language():
    out = find.locate(["2015\u5e74\u5ea6 2016\u5e743\u670831\u65e5", "2016\u5e741\u20146\u6708", "  "], ["20151231", "20160331", "20160630"])
    assert out["fiscal"] == {"20151231": {"heading": [1]}, "20160331": {"date": [1]},
                             "20160630": {"heading": [2]}}
    assert out["blank"] == [3] and out["pages"] == 3


def test_only_common_pages_and_common_signed_tokens_are_locators():
    text = "2016\u5e74\u534a\u5e74\u5ea6\u62a5\u544a \u91cd\u5927\u8c03\u6574 \u5ba1\u8ba1\u62a5\u544a\u6570\u636e(\u5355\u4f4d:\u5143)2016\u5e74\u534a\u5e74\u5ea6\u62a5\u544a\u6570\u636e \u5f52\u5c5e\u4e8e\u4e0a\u5e02\u516c\u53f8\u80a1\u4e1c\u7684\u51c0\u5229\u6da6-1,234.56-2,345.67"
    both = find.locate([text], ["20160630"])
    match = find.compare(both, both, "20160630")
    assert match["signed_pages"] == match["aligned"] == match["dated"] == [1]
    flip = find.locate([text.replace("-2,345", "2,345")], ["20160630"])
    changed = find.compare(both, flip, "20160630")
    assert changed["unequal"] and not changed["signed_pages"] and not changed["aligned"]
    moved = find.locate(["", text], ["20160630"])
    partial = find.compare(both, moved, "20160630")
    assert "owner" in partial["one_reader"] and not partial["dated"]
    assert not find.following("\u6263\u9664\u975e\u7ecf\u5e38\u6027\u635f\u76ca1,234.56", 0)


def test_no_mixing_across_documents_or_periods():
    row = ["600000", "20170801", 1, "offering", "key", [[0, "20160630", "interim"], [1, "20161231", "annual"]]]
    first = "2016\u5e74\u4e0a\u534a\u5e74 \u5f52\u5c5e\u4e8e\u6bcd\u516c\u53f8\u6240\u6709\u8005\u7684\u51c0\u5229\u6da6-1,234.50"
    item = dict(pages={n: [first, ""] for n in long.ENGINES}, issues={n: [] for n in long.ENGINES})
    record, text = find.inspect(item, row, extended=True)
    assert record["locations"] == find.pin(text) and record["empty"] == 1
    assert record["evidence"]["20160630"]["dated"] == [1]
    assert not record["evidence"]["20161231"]["dated"]
    claims = [dict(symbol="600000.SH", cutoff="20170831", period=p, reported=row[1], role=k)
              for _, p, k in row[5]]
    claims.append(dict(claims[0], cutoff="20170929"))
    full = population.fold({"A": record}, {0: ["A"], 1: ["A"]}, claims)
    assert [v["first"] for v in full] == ["within_file", "nearby", "no_attachment"]
    assert population.summary(full)["all"]["months"] == 2
    assert population.summary(full)["memberships"]["partial"]["uses"] == 2
    assert population.summary(full)["represented"]["months"] == 1
    assert find.totals({"A": record})["terms"] == 2
