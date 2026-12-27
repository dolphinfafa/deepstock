"""Veto competing parent labels and foreign headers without treating an investment reference as the filer."""
from scripts.cn_issuer_printed_fields import (
    attribute, distinguish, lines, pin, relative, resolve_fields, titles,
)

NAME = "\u7532\u4e59\u80a1\u4efd\u6709\u9650\u516c\u53f8"
SPEC = dict(code="000123", organization="one", period="20171231", company=pin(NAME), status="unmarked")
BOOK = {pin(NAME): {("000123", "one")}}
RECORD = dict(word=pin(NAME), compatible=True, votes=["layout", "pdfium", "pypdf"])
REF = "\u4e19\u4e01\u6307\u4e19\u4e01\u80a1\u4efd\u6709\u9650\u516c\u53f8(\u8bc1\u5238\u4ee3\u7801:000124)"


def sample():
    codes = [dict(code="000123", label="label", page=1, usage=None),
             dict(code="000124", label="label", page=3, usage="definition")]
    seen = [dict(period="20171231", page=1), dict(period="20161231", page=2, offset=240, reference=True)]
    physical = [dict(code="000123", page=1, use=None), dict(code="000124", page=3, use="definition"),
                dict(period="20171231", page=1, origin=[30, 50]),
                dict(period="20171231", page=2, origin=[30, 43]),
                dict(period="20161231", page=2, origin=[74, 541])]
    return dict(physical=physical, previous="other_code", errors=False,
                views={t: dict(codes=[dict(c) for c in codes], captions=[dict(c) for c in seen])
                       for t in ("layout", "raw", "pdfium", "pypdf")})


def test_code_in_a_definition_requires_a_different_full_company():
    assert lines([REF], pin(NAME))[0]["usage"] == "definition"
    assert not relative(REF, REF.index("\u8bc1\u5238"), pin("\u4e19\u4e01\u80a1\u4efd\u6709\u9650\u516c\u53f8"))
    assert not lines([REF.replace("\u6307", "\u5373")], pin(NAME))[0]["usage"]
    assert not lines(["\u80a1\u7968\u4ee3\u7801:0001234"], pin(NAME))
    assert lines(["000123"], pin(NAME))[0]["label"] == "cover"
    assert not lines(["", "000123"], pin(NAME))
    assert lines(["\u516c\u53f8\u6301\u6709\u4e19\u4e01\u80a1\u4efd\u6709\u9650\u516c\u53f8(\u7b80\u79f0\u4e19\u4e01,\u80a1\u7968\u4ee3\u7801:000124)"], pin(NAME))[0]["usage"] == "abbreviation"


def test_physical_confirmation_and_reader_independence_required():
    v = sample()
    assert resolve_fields(SPEC, v, RECORD, BOOK)["accepted"]
    v["physical"][1]["use"] = None
    assert not attribute(SPEC, v)[0]
    v = sample()
    for tag in ("pdfium", "pypdf"):
        v["views"][tag]["codes"].pop()
    assert not attribute(SPEC, v)[0]
    v = sample()
    v["physical"].pop(0)
    assert resolve_fields(SPEC, v, RECORD, BOOK)["verdict"] == "needs_earlier"
    assert not resolve_fields(SPEC, sample(), RECORD, {})["accepted"]
    assert not resolve_fields(dict(SPEC, status="cancelled"), sample(), RECORD, BOOK)["accepted"]


def test_both_headings_and_strictly_separate_body_reference():
    assert titles(["2017\u5e74\u5e74\u5ea6\u62a5\u544a\u5168\u6587"])[0]["period"] == "20171231"
    assert distinguish(SPEC, sample())[0] == "body_reference"
    for index in (1, 2):
        v = sample()
        v["physical"][-1].update(page=index, origin=[34, 43])
        assert distinguish(SPEC, v)[0] == "caption_conflict"
    v = sample()
    v["views"]["raw"]["captions"][-1]["reference"] = False
    assert distinguish(SPEC, v)[0] == "other_citation"
    v = sample()
    v["physical"].pop(2)
    assert distinguish(SPEC, v)[0] == "caption_conflict"
