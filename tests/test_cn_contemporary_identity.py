"""No corporate code may be inferred from a later filing or another inferred identity."""
from datetime import date, datetime, timedelta, timezone

import pytest

from deepstock.data.store import DataQualityError
from scripts import report_cn_contemporary_identity as study
from scripts.cn_contemporary_covers import decision, identify
from scripts.cn_contemporary_directory import classify, earlier, start


def target(day="20110430"):
    return dict(organization="company1", code="002100", day=day, period="20110331", status="unmarked",
                identifier="absent", caption="absent", company=None)


def entry(day, title, uid=11111111):
    stamp = datetime.fromisoformat(day).replace(tzinfo=timezone(timedelta(hours=8)))
    return ["002100", "finalpage/" + date.fromisoformat(day).isoformat() + f"/{uid}.PDF",
            title, int(stamp.timestamp() * 1000), 999, "company1"]


def test_double_quarter_requires_a_full_name_and_issuer_context_in_both_views():
    title = "\u6d4b\u8bd5\u80a1\u4efd\u6709\u9650\u516c\u53f8 2011 \u5e74\u7b2c\u4e00\u5b63\u5ea6\u5b63\u5ea6\u62a5\u544a\u5168\u6587"
    code = "\u8bc1\u5238\u4ee3\u7801:002100"
    a = identify([title + "\n" + code], "002100", "20110331")
    assert a["doubled"] and a["original"] == "absent" and a["corrected"] == "exact"
    assert decision(a, a, target()) == "doubled"
    assert decision(a, dict(a, legal=None), target()) == "missing_name"
    assert decision(a, dict(a, printed="other_code"), target()) == "other_code"
    assert decision(a, dict(a, doubled=False), target()) == "unverified_form"
    assert decision(a, dict(a, legal="different"), target()) == "other_name"
    for bad in ("2012\u5e74\u7b2c\u4e00\u5b63\u5ea6\u62a5\u544a", "2011\u5e74\u7b2c\u4e09\u5b63\u5ea6\u62a5\u544a", "2011\u5e74\u5e74\u5ea6\u62a5\u544a"):
        b = identify([title, bad], "002100", "20110331")
        assert decision(a, b, target()) == "competing_caption"
    for text in ("2011\u5b63\u5ea6\u5b63\u5ea6\u62a5\u544a", "2011\u5e74\u7b2c\u4e00\u5b63\u5b63\u5ea6\u62a5\u544a", "2011\u5e74\u7b2c\u4e00\u5b63\u5ea6\u5b63\u5ea6\u5b63\u5ea6\u62a5\u544a",
                 "12011\u5e74\u7b2c\u4e00\u5b63\u5ea6\u5b63\u5ea6\u62a5\u544a"):
        assert not identify([text], "002100", "20110331")["doubled"]


def test_screen_publications_before_request_and_keep_ambiguous_counterparts():
    full = entry("20110322", "2010\u5e74\u5e74\u5ea6\u62a5\u544a")
    brief = entry("20110322", "2010\u5e74\u5e74\u5ea6\u62a5\u544a\u6458\u8981", 11111112)
    update = entry("20110415", "2010\u5e74\u5e74\u5ea6\u62a5\u544a(\u4fee\u8ba2\u7248)")
    assert classify(full) == ("20101231", "full", True)
    assert classify(brief) == ("20101231", "summary", True)
    assert classify(update) == ("20101231", "full", False)
    assert study.summary_title(["\u6d4b\u8bd5\u80a1\u4efd\u6709\u9650\u516c\u53f8 2010 \u5e74\u5e74\u5ea6\u62a5\u544a\u6458\u8981"], "20101231")
    assert study.summary_title(["\u6d4b\u8bd5\u80a1\u4efd\u6709\u9650\u516c\u53f82010\u5e74\u534a\u5e74\u5ea6\u62a5\u544a\u6458\u8981"], "20100630")
    assert not study.summary_title(["\u6d4b\u8bd5\u80a1\u4efd\u6709\u9650\u516c\u53f8 2010 \u5e74\u5e74\u5ea6\u62a5\u544a\u6458\u8981"], "20100630")
    assert not study.summary_title(["2010\u5e74\u5e74\u5ea6\u62a5\u544a"], "20101231")
    assert start("20100801") == "20100101"
    prior = entry("20100429", "2009\u5e74\u5e74\u5ea6\u62a5\u544a", 11111113)
    info = earlier(target(), [brief, full, prior, entry("20110430", "2010\u5e74\u5e74\u5ea6\u62a5\u544a(\u5df2\u53d6\u6d88)")])
    assert len(info["chosen"]) == 2 and not info["warnings"]
    assert all(r["period"] == "20101231" for r in info["chosen"])
    blocked = earlier(target(), [full, brief, update, prior])
    assert [r["role"] for r in blocked["chosen"]] == ["summary"]
    assert blocked["warnings"] == [["20101231", "full", 2]]
    assert not earlier(target(), [entry("20110430", "2010\u5e74\u5e74\u5ea6\u62a5\u544a")])["chosen"]
    assert not earlier(target(), [entry("20101230", "2010\u5e74\u5e74\u5ea6\u62a5\u544a")])["chosen"]
    with pytest.raises(DataQualityError):
        earlier(target(), [brief[:-1] + ["someone_else"]])


def case():
    a = dict(legal="name", printed="absent")
    v = dict(legal="name", printed="label")
    cover = dict(verdict="doubled", layout=a, raw=a)
    row = dict(code="002100", organization="company1", period="20101231", day="20110304",
               role="summary", path="another")
    peer = dict(row, layout=v, raw=v, verdict="standard", anchor=True)
    return target(), cover, dict(chosen=[row], warnings=[]), {"another": peer}, {"name": {("002100", "company1")}}


def test_exact_unambiguous_identity_on_both_documents():
    subject, cover, selected, proof, names = case()
    assert study.verify_link(*case())["source"] == "summary"
    assert study.verify_link(subject, cover, selected, {}, names)["missing"] == ["another"]
    warn = dict(selected, warnings=[["20101231", "full", 2]])
    result = study.verify_link(subject, cover, warn, proof, names)
    assert result["source"] == "none" and result["warnings"] == ["another"]
    mismatched = {"name": {("002100", "company1"), ("002111", "company2")}}
    assert study.verify_link(subject, cover, selected, proof, mismatched)["source"] == "ambiguous_name"
    assert study.verify_link(dict(subject, identifier="other_code"), cover, selected, proof, names)["source"] == "unverified"
    proof["another"]["layout"]["printed"] = "absent"
    with pytest.raises(DataQualityError):
        study.verify_link(subject, cover, selected, proof, names)


@pytest.mark.parametrize("key,value", [
    ("organization", "company2"), ("code", "002101"), ("period", "20110331"),
    ("day", "20110430"), ("day", "20110502"), ("day", "20091201")])
def test_later_wrong_or_same_period_link_cannot_supply_a_missing_code(key, value):
    inputs = case()
    inputs[2]["chosen"][0][key] = value
    inputs[3]["another"][key] = value
    with pytest.raises(DataQualityError):
        study.verify_link(*inputs)


def test_identity_cannot_upgrade_insufficient_amounts_or_relabel_a_supplement():
    roles = ("annual", "current", "interim")
    ids = {p: dict(target(), identifier="label", caption="exact") for p in roles}
    ids["current"] = target()
    links = {"current": dict(source="summary")}
    covers = {p: dict(verdict="standard") for p in roles}
    fields = {p: dict(path=p, link="period" if p == "current" else "direct",
                      peer=None if p == "current" else p, shared=p != "annual", supplement=p == "annual") for p in roles}
    row = dict(code="002100.SZ", cut="20110531", sources=fields, columns=False, raw="insufficient_common_pages",
               augmented="unresolved", arithmetic=True)
    result = study.review_case(row, ids, {}, links, covers)
    assert result["primary"] == "insufficient_common_pages"
    assert result["annual_full"] == "unresolved" and result["annual"] == "prior"
    assert fields["current"]["link"] == "period" and not result["columns"]
    assert study.review_case(dict(row, raw="conflict"), ids, {}, links, covers)["annual"] == "conflict"


def test_verified_identity_update_counts_new_and_lost_separately():
    prior = dict(code="000001.SZ", cut="20121228", columns=True, primary="unresolved", full="subsequent",
                 annual="direct", annual_full="prior")
    after = dict(prior, primary="direct", annual_full="same_day")
    delta = study.deltas([prior], [after])
    assert delta["primary"] == {"added": 1, "lost": 0}
    assert delta["annual_full"] == {"added": 0, "lost": 1}
    assert delta["full"] == delta["annual"] == {"added": 0, "lost": 0}
    with pytest.raises(DataQualityError):
        study.deltas([prior], [dict(after, cut="20121130")])


def test_additional_full_report_scope_cannot_expand():
    from scripts.report_cn_identity_residuals import options

    with pytest.raises(DataQualityError):
        options({"file": dict(source="none", missing=["extra"])}, {})
