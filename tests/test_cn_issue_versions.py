"""Keep conflicts, alternate evidence and status warnings outside the original timeline."""
import pytest

from deepstock.data.store import DataQualityError
from scripts import report_cn_issue_versions as review

A = "a"*64
B = "b"*64


def filing(d="20200410", label="unmarked", v=A, linked="direct", warnings=()):
    return dict(code="600001", period="20200331", day=d, title=label, value=v,
                identity=linked, notes=list(warnings), pages=[4, 11])


def component(docs, kind="sole"):
    releases = [[x["day"], x["title"], "two_columns", p] for p, x in docs.items()]
    releases.sort(key=lambda x: (x[0], x[3]))
    return dict(stamp="20200410", token=A, period="20200331", releases=releases, position=kind)


def examine(docs, kind="sole"):
    return review.field("600001.SH", "20200430", component(docs, kind), docs)


def test_no_choice_within_same_day():
    docs = {"a": filing(), "b": filing(label="revised")}
    result = examine(docs, "multiple")
    assert result["same"] and result["clear"] and not result["unique"]
    assert review.gap_class([result]) == "tied"
    docs["b"]["value"] = B
    assert examine(docs, "multiple")["exact"] == "conflict"
    docs["b"]["value"] = None
    assert examine(docs, "multiple")["exact"] == "partial"
    docs["b"]["notes"] = ["dispute"]
    assert examine(docs, "multiple")["exact"] == "conflict"


def test_future_or_wrong_title_everywhere():
    docs = {"a": filing(), "b": filing("20200430", "revised")}
    with pytest.raises(DataQualityError):
        examine(docs, "newer")
    t = component({"a": docs["a"]})
    docs["a"]["title"] = "cancelled"
    with pytest.raises(DataQualityError):
        review.field("600001.SH", "20200430", t, docs)


def test_actual_original_survives_newer_copy_and_cancellation():
    docs = {"a": filing(label="cancelled"), "b": filing("20200415", "revised", B)}
    verdict = examine(docs, "cancelled")
    assert verdict["same"] and not verdict["same_visible"] and verdict["later_other"]
    assert verdict["changed"] and verdict["title"] == ["cancelled"] and verdict["last"] == "different"
    assert review.gap_class([verdict]) == "other_versions"
    docs["a"]["value"], docs["b"]["value"] = B, A
    opposite = examine(docs, "cancelled")
    assert not opposite["same"] and opposite["latest_after"] and not opposite["later_other"]


def test_identity_or_balance_is_its_own_objection():
    one = examine({"a": filing(linked="name_only")})
    assert one["same"] and not one["linked"] and review.gap_class([one]) == "identity"
    two = examine({"a": filing(warnings=["annual_quarter_warning"])})
    assert two["linked"] and not two["clear"] and review.gap_class([two]) == "other_warnings"
    assert review.gap_class([examine({"a": filing()})]) == "single"


def test_earlier_copy_needs_distinct_citation_and_is_never_original():
    docs = {"a": filing("20200409")}
    t = component(docs, "before")
    with pytest.raises(DataQualityError):
        examine(docs, "before")
    t["alternative"] = dict(date="20200411", reason="correction")
    x = review.field("600001.SH", "20200430", t, docs)
    assert x["first"] == "same" and not x["same"] and x["exact"] == "absent"
    assert review.gap_class([x]) == "missing_day"


def test_unit_and_missing_annual_column_keep_the_weaker_numeric_reading():
    for flag in ("units", "annual_no_shared_column"):
        observed = examine({"a": filing(warnings=[flag])})
        assert observed["same"] and observed["linked"] and not observed["clear"]
