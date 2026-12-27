"""Synthetic issuer name, printed code, calendar and individual evidence checks."""
from copy import deepcopy

import pytest

from deepstock.data.store import DataQualityError
from scripts import cn_printed_issuer as names
from scripts import report_cn_printed_controls as controls
from scripts import report_cn_printed_months as months
from scripts import report_cn_additional_index as cases


NAME = "\u7532\u4e59\u670d\u52a1\u80a1\u4efd\u516c\u53f8"
OLD = "\u4e19\u4e01\u5b9e\u4e1a\u80a1\u4efd\u6709\u9650\u516c\u53f8"


def sample(*, company=NAME, other=None, code="600001", cover=True, intro=True, preparer=False, one=False):
    first = ("\u516c\u53f8\u4ee3\u7801:" + code + "\n" if code else "") + (company + "\n" if cover else "") + "2019\u5e74\u7b2c\u4e09\u5b63\u5ea6\u62a5\u544a"
    later = "\u516c\u53f8\u7684\u4e2d\u6587\u540d\u79f0:" + (other or company) if intro else ""
    tail = "\u7f16\u5236\u5355\u4f4d:" + company if preparer else ""
    lines = [first + "\n" + later, tail] if one else [first, later, tail]
    readings = {k: lines[:] for k in ("pdfium", "pypdf")}
    evidence = dict(pages=readings)
    identities = {k: dict(identity=names.identify(v, "600001", "20190930")) for k, v in readings.items()}
    return dict(identities, complete=True, proof=names.pin(evidence), code="600001", period="20190930",
                pages=len(lines)), evidence


def test_short_suffix_requires_both_readers_and_multiple_locations():
    row, text = sample()
    proof = names.evidence(row, text)
    assert proof["status"] == "corroborated" and proof["short"] and proof["legal"] == names.pin(NAME)
    assert proof["categories"] == ["cover", "intro"]
    controls.confirm(row, proof)


def test_independent_labelled_positions_when_cover_has_no_name():
    row, text = sample(company=OLD, cover=False, preparer=True)
    proof = names.evidence(row, text)
    assert proof["status"] == "corroborated" and not proof["short"]
    assert proof["categories"] == ["intro", "preparer"]


@pytest.mark.parametrize("options,status", [
    ({"other": OLD}, "competing"), ({"code": ""}, "no_code"), ({"one": True}, "single_context"),
    ({"intro": False}, "single_context"), ({"intro": False, "cover": False}, "no_shared_name"),
])
def test_single_appearance_code_absence_or_competing_names(options, status):
    row, text = sample(**options)
    item = names.evidence(row, text)
    assert item["status"] == status and "legal" not in item


@pytest.mark.parametrize("prefix", ["\u5b50", "\u80a1\u4e1c", "\u539f", "\u88ab\u5408\u5e76", "\u66f4\u540d\u524d"])
def test_other_company_headings_are_not_issuer_names(prefix):
    assert not names.labels(["", prefix + "\u516c\u53f8\u5168\u79f0:" + NAME])


def test_reader_conflicts_or_a_new_code_do_not_create_agreement():
    row, text = sample()
    text["pages"]["pypdf"][1] = "\u516c\u53f8\u540d\u79f0:" + OLD
    assert names.evidence(row, text)["status"] == "competing"
    row, text = sample(code="600002")
    with pytest.raises(DataQualityError):
        names.evidence(row, text)


def test_cannot_replace_a_prior_direct_or_incomplete_reading():
    row, text = sample(company=OLD)
    with pytest.raises(DataQualityError):
        names.evidence(row, text)
    row, text = sample()
    assert names.evidence(dict(row, complete=False), None)["status"] == "incomplete"


@pytest.mark.parametrize("change", ["label", "position", "page", "proof", "competing", "old_legal", "code"])
def test_validation_on_second_host(change):
    row, text = sample()
    entry = names.evidence(row, text)
    if change == "label":
        entry["positions"][0][0] = "other"
    elif change == "position":
        entry["positions"][1][1] = 1
    elif change == "page":
        entry["positions"][1][1] = row["pages"] + 1
    elif change == "proof":
        row["proof"] = "changed"
    elif change == "competing":
        entry["names"] = 2
    elif change == "old_legal":
        row["pdfium"]["identity"]["legal"] = names.pin(OLD)
    else:
        row["pypdf"]["identity"]["printed"] = "other_code"
    with pytest.raises(DataQualityError):
        controls.confirm(row, entry)


def identity():
    base = dict(code="600001", period="20190930", stamp="20191030", label="unmarked", complete=True,
                publisher="uncertain_name", anchors=[], legal=None, combined="unchanged")
    new = dict(name=names.pin(NAME), reading="corroborated", legacy=False)
    return base, new


@pytest.mark.parametrize("field,value,reason", [
    ("label", "revised", "title"), ("label", "cancelled", "title"),
    ("code", "601313", "transition"), ("code", "601360", "transition"),
])
def test_marked_publications_and_historical_transitions(field, value, reason):
    base, new = identity()
    base[field] = value
    verdict = controls.dated({"p": base}, {"p": new})["p"]
    assert not verdict["eligible"] and verdict["reasons"] == [reason]
    with pytest.raises(DataQualityError):
        months.update(base, verdict, wide=True)


def test_prior_name_is_visible_and_later_reuse_cannot_change_the_old_decision():
    base, new = identity()
    other = dict(base, stamp="20190901", period="20190630", legal=names.pin(OLD), publisher="direct")
    later = dict(base, stamp="20191101", code="600002", legal=new["name"], publisher="direct")
    result = controls.dated({"p": base, "q": other, "r": later}, {"p": new})["p"]
    assert result["eligible"] and result["different_earlier"]
    with pytest.raises(DataQualityError):
        months.update(base, result, wide=False)
    altered = months.update(base, result, wide=True)
    assert altered == dict(base, legal=new["name"], publisher="direct")
    later["stamp"] = "20191029"
    verdict = controls.dated({"p": base, "q": other, "r": later}, {"p": new})["p"]
    assert not verdict["eligible"] and verdict["reasons"] == ["other_code"]


def test_competing_same_day_codes_and_duplicate_titles():
    base, new = identity()
    other = dict(base, legal=names.pin(OLD), publisher="direct")
    verdict = controls.dated({"p": base, "q": other}, {"p": new})["p"]
    assert verdict["reasons"] == ["tie", "other_name"]


def earlier():
    return dict(symbol="600001.SH", cutoff="20191129", pair="p", state="open", result="same_sign",
                with_before=False, gained={}, group="all_sole")


def hit():
    return dict(status="without_before", group="all_sole", earlier=[])


@pytest.mark.parametrize("keys,expected", [
    ([], "open"), (["caption_direct"], "new_restricted"), (["caption_earlier"], "new_conditional"),
    (["stable_issuer", "printed_issuer"], "new_restricted"), (["printed_issuer"], "new_conditional"),
])
def test_no_cross_counting(keys, expected):
    row = cases.extend(earlier(), {k: hit() for k in keys})
    assert row["state"] == expected and cases.counts([row])["hits"] == int(bool(keys))


def test_existing_demonstration_never_becomes_an_increment():
    prior = dict(earlier(), state="individual", gained={"september": "without_before"})
    result = cases.extend(prior, {"caption_direct": dict(hit(), earlier=["september"])})
    counts = cases.counts([result])
    assert counts["states"] == {"individual": 1} and counts["prior_overlap"] == {"caption_direct": 1}
    assert counts["hits"] == 1 and not counts["new"]


def test_mismatched_subset_and_unsupported_changes_are_rejected():
    v = {k: {} for k in cases.ADDITIONAL}
    v["stable_issuer"]["month"] = hit()
    with pytest.raises(DataQualityError):
        cases.relationships(v)
    v["printed_issuer"] = deepcopy(v["stable_issuer"])
    assert cases.relationships(v)["stable_issuer/printed_issuer"] == 1
    for variant in (dict(hit(), status="unsupported"), dict(hit(), group="versions"), dict(hit(), earlier=["x"])):
        with pytest.raises(DataQualityError):
            cases.extend(earlier(), {"caption_direct": variant})
