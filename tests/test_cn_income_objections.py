"""Test signed quarter readings without private data or supplier comparisons."""
import pytest

from deepstock.data.store import DataQualityError
from scripts import report_cn_income_objections as review
from scripts.report_cn_income_objection_list import selected
from scripts.report_cn_correction_evidence import amount


def panels(*, title="\u4e5d\u30012019\u5e74\u5206\u5b63\u5ea6\u4e3b\u8981\u8d22\u52a1\u6570\u636e", unit="\u5355\u4f4d:\u5143\u5e01\u79cd:\u4eba\u6c11\u5e01", quarters=review.QUARTERS, months=review.MONTHS,
           owner=review.OWNER, tail="\u5f52\u5c5e\u4e8e\u4e0a\u5e02\u516c\u53f8\u80a1\u4e1c\u7684\u6263\u9664", period="20191231", parts=None, split=False, offset=0,
           run=False, shift=0, revenue="\u8425\u4e1a\u6536\u5165", move=False, dy=3, duplicate=False):
    def columns(data):
        return list(zip([170, 268, 366, 464], data, strict=True))
    rows = [
        [(40, title)], [(40, unit)], columns(quarters), columns(months),
        [(40, revenue), *columns(["9.99", "8.50", "0.85", "1.90"])], [(40, owner[:7])],
        columns(parts or ["1.00", "-1,205.05", "0.01", "1.00"]), [(40, owner[7:])], [(40, tail)],
    ]
    points = {i: {k: [] for k in review.READERS} for i in (5, 6)}
    for n, cells in enumerate(rows):
        pg = 5 if move and not n else 6
        for x, token in cells:
            y = 600 - 24*n
            points[pg]["pdfium"].extend([x+5*j, y+dy, glyph] for j, glyph in enumerate(token))
            stream = points[pg]["pypdf"]
            if run and n == 6 and x == 268:
                stream[-1][2] += token
            elif split and n == 6 and x == 268:
                stream.extend([[x, y, token[:5]], [x+25+offset, y, token[5:]]])
            else:
                stream.append([x+(shift if n == 6 else 0), y, token])
    if duplicate:
        for e in review.READERS:
            points[5][e] = points[6][e]
    return review.quarterly(points, period, 6)


@pytest.mark.parametrize("options", [{}, {"split": True}, {"split": True, "offset": 5}, {"dy": 7}])
def test_positions_and_signed_cumulative(options):
    result = panels(**options)
    assert result["values"] == [amount(x) for x in (100, -120505, 1, 100, 100, -120405, -120404, -120304)]
    assert len(result["evidence"]) == 2


@pytest.mark.parametrize("opts", [
    {"title": "\u4e5d\u30012018\u5e74\u5206\u5b63\u5ea6\u4e3b\u8981\u8d22\u52a1\u6570\u636e"}, {"period": "20190630"}, {"unit": "\u5355\u4f4d:\u5343\u5143\u5e01\u79cd:\u4eba\u6c11\u5e01"},
    {"unit": "\u5355\u4f4d:\u5143"}, {"unit": "\u5355\u4f4d:\u5143\u5e01\u79cd:\u7f8e\u5143"}, {"quarters": review.QUARTERS[::-1]},
    {"months": review.MONTHS[::-1]}, {"owner": "\u5f52\u5c5e\u4e8e\u4e0a\u5e02\u516c\u53f8\u80a1\u4e1c\u7684\u6263\u9664\u975e\u7ecf\u5e38\u6027\u635f\u76ca\u7684\u51c0\u5229\u6da6"},
    {"tail": "\u7ecf\u8425\u6d3b\u52a8"}, {"run": True}, {"split": True, "offset": 6}, {"shift": 6}, {"dy": 8},
    {"move": True}, {"duplicate": True}, {"parts": ["1.00", "0.00", "-0.00", "1.01"]},
    {"parts": ["1.00", "0.00", "-0.123", "0.99"]}, {"revenue": "\u8425\u4e1a\u5916\u6536\u5165"},
    {"parts": ["1.00", "0.00", "1,01.20", "3.99"]},
])
def test_refuse_changed_amount_or_header(opts):
    with pytest.raises(DataQualityError):
        panels(**opts)


@pytest.mark.parametrize("delta", [0, -1, 2])
def test_no_inferred_credit_for_matching_or_nearby_total(delta):
    result = panels()
    evidence = {"pdfium": {"quarters": []}, "pypdf": {"quarters": [[6, 20, *result["values"]]]}}
    native = {"pdfium": [], "pypdf": [[6, delta]]}
    out = review.compare(result, evidence, -120304 + delta, native)
    assert out["delta_fen"] == delta and out["original_readers"] == 1
    assert "pair" not in out
    with pytest.raises(DataQualityError):
        review.compare(result, evidence, -120303 + delta, native)
    evidence["pypdf"]["quarters"][0][3] = amount(1234)
    with pytest.raises(DataQualityError):
        review.compare(result, evidence, -120304 + delta, native)


def test_objection_scope_never_accepts_a_pair():
    row = dict(scope="additional", pair=None, period="20190930", original="source", result="attribution")
    papers = {"p": dict(period=row["period"], code="000001", source_record="source")}
    assert selected({"p": row}, papers)[0][4] == "attribution"
    assert not selected({"p": dict(row, result="period")}, papers)
    with pytest.raises(DataQualityError):
        selected({"p": dict(row, pair=["a", "b"])}, papers)
