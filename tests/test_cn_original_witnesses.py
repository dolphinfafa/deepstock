"""A display or differently dated version never overwrites the dated control."""
import pytest

from deepstock.data.store import DataQualityError
from scripts.report_cn_original_witnesses import by_term, combine, field, result


def doc(day, token=None, display=None):
    return dict(day=day, current=token, displayed=display, proof="receipt", title="unmarked",
                identity="direct", flags=[])


def position():
    return dict(issuer="000001", added=True, period="20171231", publication="20180328", amount="before",
                series=["first", "last"], days=["20180328", "20180411"], exact=["first"],
                match="incomplete", supplemental=None, before=0, after=1)


def test_new_witness_leaves_original_and_clocks_intact():
    docs = {"first": doc("20180328", "before"), "last": doc("20180411", "now")}
    t = position()
    got = field(t, "20180430", docs)
    assert got["original"] == t["match"] == "incomplete"
    assert got["match"] == got["first"] == "same" and got["last"] == "different"
    assert got["changed"] and not got["all_versions"]
    assert by_term([got, got])["keys"] == {"same": 1}
    with pytest.raises(DataQualityError):
        field(t, "20180411", docs)
    with pytest.raises(DataQualityError):
        field(dict(t, exact=[]), "20180430", docs)
    other = field(dict(t, exact=[], publication="20180329"), "20180430", docs)
    assert other["match"] == "absent" and other["first"] == "same"


def test_competing_and_rounded_evidence_kept_separate():
    docs = {"a": doc("x", "a"), "b": doc("x", "a"), "c": doc("x", "c"),
            "d": doc("x", None, "a"), "e": doc("x")}
    assert result([], "a", docs) == "absent"
    assert result("d", "a", docs) == "display_equal"
    assert result("d", "b", docs) == "display_other"
    assert result("e", "a", docs) == "unknown"
    assert result("ab", "a", docs) == "tie_same"
    assert result("ac", "z", docs) == "tie_conflict"
    assert result("ad", "a", docs) == "tie_mixed"
    assert not combine("a", doc("x"), dict(step=100, printed="a"), None, {})["current"]
    with pytest.raises(DataQualityError, match="Different"):
        combine("a", doc("x"), dict(step=1, printed="a"), dict(amount="other"), {})
    with pytest.raises(DataQualityError, match="dispute"):
        combine("a", dict(doc("x"), flags=["dispute"]), dict(step=1, printed="a"), None, {})
