"""Require complete labelled legal names, preserve competing codes and dated corrections."""
from scripts.cn_issuer_notice_readings import exact_days, inspect, legal, reconcile, CORRECT, pin

OLD = "\u7532\u4e59\u80a1\u4efd\u6709\u9650\u516c\u53f8"
NEW = "\u4e19\u4e01\u80a1\u4efd\u6709\u9650\u516c\u53f8"
BODY = "\u516c\u53f8\u540d\u79f0\u53d8\u66f4\u4e3a\u201c" + NEW + "\u201d\u3002\u5df2\u5b8c\u6210\u5de5\u5546\u53d8\u66f4\u767b\u8bb0\u5e76\u9886\u53d6\u8425\u4e1a\u6267\u7167\u3002"
START = "\u8bc1\u5238\u4ee3\u7801:000123\n" + OLD + "\n"


def read(s, *, other=None, error=False):
    views = {"pypdf": inspect([s], "000123"), "pdfium": inspect([s if other is None else other], "000123")}
    return reconcile(views, "000123", {"pdfium": [1] if error else []})


def test_heading_is_distinct_from_new_legal_name_and_abbreviation_date():
    data = read(START + BODY + "\u8bc1\u5238\u7b80\u79f0\u542f\u7528\u65f6\u95f4:2014\u5e7410\u670813\u65e5\u3002")
    assert data["name"] == pin(OLD) and data["declared"] == pin(NEW)
    assert data["registration"] and data["licence"] and data["agreed"]["dates"] == ["20141013"]
    assert not read(START + "\u62df\u53d8\u66f4\u8bc1\u5238\u7b80\u79f0\u4e3a\u201c\u4e19\u4e01\u201d\u3002")["registration"]
    assert not legal(OLD + NEW) and not legal("\u7532\u4e59\u6709\u9650\u516c\u53f8")


def test_vetoes_foreign_codes_multiple_names_unlabelled_numbers_and_missing_readers():
    msg = START + BODY
    assert not read(msg, other=msg + "\n\u80a1\u7968\u4ee3\u7801:600002")["printed"]
    assert read(msg, other=msg + "\n\u80a1\u7968\u4ee3\u7801:600002")["conflicting"]
    assert read(msg, other=START)["declared"] is None
    assert not read(msg, error=True)["complete"]
    assert not read("000123\n" + OLD)["name"]
    assert not read(START + NEW)["name"]
    assert not read(START + BODY, other=START.replace(OLD, NEW) + BODY)["name"]


def test_only_explicit_correction_is_recognized():
    text = "\u540d\u79f0\u548c\u7b80\u79f0\u751f\u6548\u65e5\u671f\u4e3a:2014\u5e7410\u670827\u65e5\u3002\u66f4\u6b63\u4e3a\u201c2\u3001\u540d\u79f0\u548c\u7b80\u79f0\u751f\u6548\u65e5\u671f\u4e3a:2014\u5e7410\u670822\u65e5\u201d\u3002"
    assert exact_days(CORRECT, text) == ["20141022"]
    data = read(START + text)
    assert data["agreed"]["before"] == ["20141022", "20141027"]
    assert data["agreed"]["after"] == ["20141022"]
    assert "after" not in read(START + text, other=START)["agreed"]
