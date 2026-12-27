"""Strict chronological evidence, distinct origins and guardrails on the primary issue sample."""
import pytest

from deepstock.data.store import DataQualityError
from scripts import cn_primary_issues as audit


def test_reconcile_rejects_one_changed_term_and_wrong_prior_class():
    c, d = "600001.SH", "20200630"
    row = [c, d, "same_period_addition", "none", "unresolved"]
    terms = [["current", "20200331", "20200429", "a"*64],
             ["annual", "20191231", "20200426", "b"*64],
             ["interim", "20190331", "20190426", "c"*64]]
    state = [c, {"joined": terms}, {"1": None, "joined": "f"*64}, None]
    parts = {r: dict(period=p, stamp=s, token=t) for r, p, s, t in terms}
    source = dict(c=c, cut=d, parts=parts, signed="f"*64)
    prior = dict(code=c, cut=d, primary="unresolved", annual="unresolved")
    audit.reconcile(row, state, source, prior, "primary_incomplete")
    with pytest.raises(DataQualityError):
        audit.reconcile(row, state, source, prior, "primary_pair")
    parts["annual"]["token"] = "e"*64
    with pytest.raises(DataQualityError):
        audit.reconcile(row, state, source, prior, "primary_incomplete")


def fixture_rows():
    stamp = "20200429"
    a, b = ("finalpage/2020-04-29/120700000" + n + ".PDF" for n in "12")
    meta = {a: dict(day=stamp, period="20200331", code="600001", status="cancelled")}
    meta[b] = dict(meta[a], status="revised")
    papers = {p: dict(date=stamp, digest=h*64) for p, h in ((a, "a"), (b, "b"))}
    term = dict(period="20200331", stamp=stamp, token="c"*64,
                releases=[[stamp, meta[p]["status"], "two_columns", p] for p in (a, b)])
    return term, meta, papers


def test_bind_all_ties_even_if_label_looks_cancelled():
    term, meta, papers = fixture_rows()
    files = {}
    out = audit.bind("600001.SH", "20200630", term, meta, papers, files)
    assert files.keys() == meta.keys() and len(out["releases"]) == 2 and out["position"] == "multiple"
    with pytest.raises(DataQualityError):
        audit.bind("600001.SH", "20200429", term, meta, papers, {})
    with pytest.raises(DataQualityError):
        audit.bind("600002.SH", "20200630", term, meta, papers, {})


def test_bind_preserves_missing_and_rejects_duplicate():
    t, meta, docs = fixture_rows()
    assert audit.bind("600001.SH", "20200630", dict(t, releases=[]), meta, docs, {})["position"] == "absent"
    t["releases"] = t["releases"][:1] * 2
    with pytest.raises(DataQualityError):
        audit.bind("600001.SH", "20200630", t, meta, docs, {})
