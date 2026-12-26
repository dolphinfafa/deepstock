"""Scaled public disclosures. Never use an amount equality to choose a row."""
from copy import deepcopy

import pytest

from deepstock.data.store import DataQualityError
from scripts import cn_prior_scaled as scaled
from scripts import report_cn_prior_allocations as link
from scripts.report_cn_correction_evidence import amount

SAMPLE = """\u6d4b\u8bd5\u79d1\u6280\u80a1\u4efd\u6709\u9650\u516c\u53f82019\u5e74\u7b2c\u4e09\u5b63\u5ea6\u62a5\u544a
\u80a1\u7968\u4ee3\u7801:000063
\u9879\u76ee
\u5408\u5e76\u6570 \u516c\u53f8\u6570 \u5408\u5e76\u6570 \u516c\u53f8\u6570
\u4e00\u3001\u8425\u4e1a\u6536\u5165 42,127 62,584 14,529 1,445
\u56db\u3001\u51c0\u5229\u6da6 1,250 500 (750) 700
\u5f52\u5c5e\u4e8e\u6bcd\u516c\u53f8\u666e\u901a\u80a1\u80a1\u4e1c 900 380 (1,150) 430
\u5f52\u5c5e\u4e8e\u6c38\u7eed\u7968\u636e\u6301\u6709\u8005 150 120 325 270
\u5c11\u6570\u80a1\u4e1c\u635f\u76ca 200 - 75 -
\u4e94\u3001\u5176\u4ed6\u7efc\u5408\u6536\u76ca\u7684\u7a0e\u540e\u51c0\u989d
\u5f52\u5c5e\u4e8e\u6bcd\u516c\u53f8\u666e\u901a\u80a1\u80a1\u4e1c 234 1,922 134 125
\u5229\u6da6\u8868
\u8d27\u5e01\u5355\u4f4d:\u4eba\u6c11\u5e01\u5343\u5143
2019\u5e741-9\u6708 2018\u5e741-9\u6708"""


def view(first=SAMPLE, second=None, code="000063"):
    data = dict(pages={"pdfium": [first], "pypdf": [first if second is None else second]},
                issues={"pdfium": [], "pypdf": []}, source="original")
    return scaled.document(data, code, "20190930", "texts")


def test_thousands_group_columns_exclude_company_oci_and_perpetual():
    row = view()
    assert row["identity"] == "direct" and row["complete"]
    allocation = row["common"]
    assert allocation["current"] == dict(parent=amount(90000000), other=amount(15000000),
                                           combined=amount(105000000), balanced=True)
    assert allocation["previous"] == dict(parent=amount(-115000000), other=amount(32500000),
                                            combined=amount(-82500000), balanced=True)
    assert len(row["pdfium"]["entries"]["ordinary"]) == 1
    assert not view(second=SAMPLE.replace("900 380", "900 381").replace("1,150", "1,151"))["common"]
    assert view(SAMPLE.replace("1,250", "1,255"))["common"]["current"]["balanced"] is False


@pytest.mark.parametrize("a,b", [
    ("\u4eba\u6c11\u5e01\u5343\u5143", "\u4eba\u6c11\u5e01\u5143"), ("\u4eba\u6c11\u5e01\u5343\u5143", "\u7f8e\u5143\u5343\u5143"), ("2019\u5e741-9\u6708", "2019\u5e747-9\u6708"),
    ("\u5408\u5e76\u6570 \u516c\u53f8\u6570", "\u516c\u53f8\u6570 \u5408\u5e76\u6570"), ("\u5229\u6da6\u8868", "\u6bcd\u516c\u53f8\u5229\u6da6\u8868"),
])
def test_reject_wrong_units_horizon_and_order(a, b):
    assert view(SAMPLE.replace(a, b))["common"] is None


def test_never_coerce_missing_other_column_to_zero():
    got = view(SAMPLE.replace("325 270", "- -"))
    assert got["common"]["current"]["balanced"] is True
    earlier = got["common"]["previous"]
    assert earlier["parent"] == amount(-115000000)
    assert earlier["combined"] is earlier["other"] is earlier["balanced"] is None


def test_quarter_and_cumulative_use_last_columns_with_positive_and_negative_signs():
    doc = """\u6d4b\u8bd5\u79d1\u6280\u80a1\u4efd\u6709\u9650\u516c\u53f82019\u5e74\u7b2c\u4e09\u5b63\u5ea6\u62a5\u544a
    \u80a1\u7968\u4ee3\u7801:600188
    \u5408\u5e76\u5229\u6da6\u8868 2019\u5e741\u20149\u6708 \u5355\u4f4d:\u5343\u5143 \u5e01\u79cd:\u4eba\u6c11\u5e01
    \u672c\u671f\u91d1\u989d(7-9\u6708) \u4e0a\u671f\u91d1\u989d(7-9\u6708)
    \u5e74\u521d\u81f3\u62a5\u544a\u671f\u671f\u672b\u91d1\u989d(1-9\u6708) \u4e0a\u5e74\u5e74\u521d\u81f3\u62a5\u544a\u671f\u671f\u672b\u91d1\u989d(1-9\u6708)
    \u4e94\u3001\u51c0\u5229\u6da6 55 70 1,200 -1,400
    1.\u5f52\u5c5e\u4e8e\u6bcd\u516c\u53f8\u80a1\u4e1c\u7684
    \u51c0\u5229\u6da6\uff08\u51c0\u4e8f\u635f\u4ee5\u201c-\u201d\u53f7\u586b\u5217\uff09 32 20 900 -1,500
    2.\u5f52\u5c5e\u4e8e\u6bcd\u516c\u53f8\u5176\u4ed6\u6743
    \u76ca\u5de5\u5177\u6301\u6709\u8005\u7684\u51c0\u5229\u6da6 25 10 200 120
    3.\u5c11\u6570\u80a1\u4e1c\u635f\u76ca 0 40 100 -20"""
    z = view(doc, code="600188")["common"]
    assert z["current"]["parent"] == amount(90000000)
    assert z["previous"]["combined"] == amount(-138000000)
    assert z["current"]["balanced"] and z["previous"]["balanced"]
    assert not view(doc.replace("(1-9\u6708)", "(7-9\u6708)"), code="600188")["common"]


def test_geometric_report_uses_ordered_header_groups():
    pts = [(20, 810, "\u8d27\u5e01\u5355\u4f4d:\u4eba\u6c11\u5e01\u5343\u5143"), (80, 803, "\u9879\u76ee2020\u5e741-9\u67082019\u5e741-9\u6708")]
    for i, word in enumerate(("\u5408\u5e76\u6570", "\u516c\u53f8\u6570") * 2):
        pts.append((200 + i*70, 790, word))
    rows = [["\u56db\u3001\u51c0\u5229\u6da6", "540", "7", "630", "18"], ["\u5f52\u5c5e\u4e8e\u6bcd\u516c\u53f8\u666e\u901a\u80a1\u80a1\u4e1c", "420", "5", "610", "8"],
            ["\u5f52\u5c5e\u4e8e\u6c38\u7eed\u7968\u636e\u6301\u6709\u8005", "30", "2", "40", "10"], ["\u5c11\u6570\u80a1\u4e1c\u635f\u76ca", "90", "-", "-20", "-"],
            ["\u4e94\u3001\u5176\u4ed6\u7efc\u5408\u6536\u76ca"]]
    for i, row in enumerate(rows):
        pts.append((20, 770 - i*12, row[0]))
        pts.extend((200 + j*70, 770 - i*12, s) for j, s in enumerate(row[1:]))
    result = scaled.geometry(list(reversed(pts)))
    assert result["allocation"]["previous"]["balanced"] is True
    assert result["allocation"]["previous"]["combined"] == amount(65000000)
    for changes in (pts[:2] + pts[3:], pts[:8] + pts[9:]):
        with pytest.raises(DataQualityError):
            scaled.geometry(changes)


def test_printed_attribution_does_not_establish_issuer_support_or_fen_precision():
    prior, new = view()["common"].values()
    assert link.relation(new["parent"], new) == "parent"
    assert link.relation(new["combined"], new) == "combined"
    assert link.relation("!", new) == "unresolved"
    assert link.relation(prior["other"], new) == "outside"
    accepted = dict(title="unmarked", identity="direct", parent_supported=True)
    assert link.clean({"p": accepted})
    assert not link.clean({"p": accepted, "q": accepted})
    for bad in (dict(title="cancelled"), dict(identity="name_only"), dict(parent_supported=False)):
        assert not link.clean({"p": dict(accepted, **bad)})
    saved = dict(records={"p": view()}, geometry={})
    changed = deepcopy(saved)
    changed["geometry"]["p"] = {"pypdf": {}, "pdfium": {}}
    with pytest.raises(DataQualityError):
        link.allocation(changed, "p")

def test_annual_wrapped_minority_and_loss_caption_require_both_readers():
    page = """\u6d4b\u8bd5\u79d1\u6280\u80a1\u4efd\u6709\u9650\u516c\u53f82017\u5e74\u5e74\u5ea6\u62a5\u544a
\u80a1\u7968\u4ee3\u7801:600188
\u5408\u5e76\u5229\u6da6\u88682017\u5e741-12\u6708\u5355\u4f4d:\u5343\u5143\u5e01\u79cd:\u4eba\u6c11\u5e01\u672c\u671f\u53d1\u751f\u989d\u4e0a\u671f\u53d1\u751f\u989d
\u51c0(\u4e8f\u635f)/\u5229\u6da6 (300) 850
(\u4e8c)\u6309\u6240\u6709\u6743\u5f52\u5c5e\u5206\u7c7b 1.\u5c11\u6570\u80a1\u4e1c\u635f\u76ca 90
-15
2.\u5f52\u5c5e\u4e8e\u6bcd\u516c\u53f8\u80a1\u4e1c\u7684\u51c0\u5229\u6da6 (450) 800
3.\u5f52\u5c5e\u4e8e\u6bcd\u516c\u53f8\u5176\u4ed6\u6743\u76ca\u5de5\u5177\u6301\u6709\u8005\u7684\u51c0\u5229\u6da6 60 65"""
    def item(peer):
        data = dict(source="d", pages=dict(pdfium=[page], pypdf=[peer]), issues={"pypdf": [], "pdfium": []})
        return scaled.document(data, "600188", "20171231", "b", annual_supplement=True)["common"]

    second = page.replace("90\n-15", "90 -15")
    assert item(second)["current"]["balanced"] and item(second)["previous"]["balanced"]
    assert item(second.replace("-15", "15")) is None
    assert item(second.replace("\u4eba\u6c11\u5e01", "\u6e2f\u5e01")) is None
    assert scaled.annual_lines(["1.\u5c11\u6570\u80a1\u4e1c\u635f\u76ca 90", "-15", "2.\u5f52\u5c5e\u4e8e\u6bcd\u516c\u53f8\u80a1\u4e1c\u7684\u51c0\u5229\u6da6"])[0].endswith("90")
    with pytest.raises(DataQualityError):
        scaled.scan([page], "600188", "20170930", annual_supplement=True)

def test_annual_supplement_is_explicitly_passed_to_each_reader(monkeypatch, tmp_path):
    from scripts import report_cn_prior_scaled as reader
    from deepstock.data.store import write_json
    index = {str(i): ["20171231", "600188", 100] for i in range(10)}
    receipts = {p: ["key"] for p in index}
    write_json(tmp_path / reader.YEARS / "manifests" / "additional.json",
               dict(records=receipts, descriptions=reader.pin(index), sha256=reader.pin(receipts)))
    monkeypatch.setitem(reader.LEDGERS, reader.YEARS, reader.pin(receipts))
    monkeypatch.setattr(reader, "descriptions", lambda *args, **kw: index)
    monkeypatch.setattr(reader, "resolve", lambda *args: ("file", "key"))
    monkeypatch.setattr(reader, "cached", lambda *args: ("data", "proof"))
    monkeypatch.setattr(reader, "document", lambda *args, annual_supplement: annual_supplement)
    for switch in (True, False):
        record = reader.archive(tmp_path, tmp_path, True, supplement=switch)
        assert all(value is switch for value in record["records"].values())
    with pytest.raises(DataQualityError):
        reader.archive(tmp_path, tmp_path, False, supplement=True)
