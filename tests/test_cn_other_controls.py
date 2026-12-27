"""Verify original C1 report timing and signed fields without altering a gap."""
import pytest

from deepstock.data.store import DataQualityError
from scripts.report_cn_other_controls import additional, compare, distinct, verdict, witness
from scripts.report_cn_other_readings import pin

A, B = pin(1), pin(-1)
C, P, D, T = "000001", "20190331", "20190401", "20190628"


def doc(current=A, physical=A):
    return dict(complete=True, name="issuer", native=[[3, "summary_pair", current, B, None]] if current else [],
                disputes=[False, False, False],
                table=dict(status="verified" if physical else "none", original="period",
                           tables={"a": dict(printed=[physical, B], mode="interval", issuer="issuer")} if physical else {}))


def row(paths, version, day=D, **kwargs):
    info = dict(period=P, publication=day, missing=True)
    pos = dict(info, gaps=[], status=version, exact=[x[1] for x in paths if x[0] == day],
               series=[x[1] for x in paths], same_day=[])
    month = dict(code=C+".SZ", cutoff=T, terms=dict(interim=pos))
    return month, dict(info, issuer=C, amount=A, role="interim", alerts=[], **kwargs)


def measurement(day=D, token=A, title="unmarked"):
    return dict(witness(doc(token, token), "direct"), issuer=C, period=P, day=day, title=title)


def test_current_amount_is_not_the_comparative():
    result = witness(doc(), "direct")
    assert result["current"] == A and result["physical"] and result["native"] and not result["flags"]
    assert verdict(["a"], B, {"a": result}) == "different"
    assert witness(doc(None, None), "direct")["current"] is None


def test_incomplete_or_disputed_results_stay_separate():
    assert witness(dict(complete=False), "incomplete")["current"] is None
    assert witness(doc(A, B), "direct")["current"] is None
    assert witness(dict(doc(), disputes=[True, False, False]), "direct")["current"] is None
    x = doc()
    x["disputes"][1] = True
    x["table"]["tables"]["a"].update(mode="cover", issuer="other")
    found = witness(x, "name_only")
    assert found["current"] == A and set(found["flags"]) == {
        "other_columns", "cover_only", "preparer", "issuer_name_only"}


def test_multiple_same_day_copies_are_not_unique_even_if_identical():
    paths = [[D, p, "unmarked", 1] for p in ("a", "b")]
    r, v = row(paths, "multiple")
    readings = {"a": measurement(), "b": measurement()}
    got = compare(r, "interim", v, paths, readings, {})
    assert got["match"] == "tie_same" and not got["physical"] and got["all_versions"]
    assert "tied" in got["flags"]
    readings["b"]["current"] = B
    assert compare(r, "interim", v, paths, readings, {})["match"] == "tie_conflict"
    readings["b"]["current"] = None
    assert compare(r, "interim", v, paths, readings, {})["match"] == "tie_incomplete"


def test_later_agreement_cannot_repair_a_disclosure_date():
    date = "20190415"
    paths = [[D, "a", "unmarked", 1], [date, "b", "revised", 2]]
    r, v = row(paths, "newer")
    reads = {"a": measurement(token=B), "b": measurement(date, title="revised")}
    result = compare(r, "interim", v, paths + [[T, "future", "revised", 3]], reads, {})
    assert result["first"] == result["match"] == "different" and result["last"] == "same"
    assert result["after"] == 1 and result["changed"] and result["difference"] and not result["all_versions"]
    assert result["series"] == ["a", "b"]
    with pytest.raises(DataQualityError):
        compare(dict(r, cutoff=date), "interim", v, paths, reads, {})


def test_earlier_different_copy_and_cancelled_exact_copy():
    paths = [[D, "a", "unmarked", 1], ["20190402", "b", "cancelled", 2]]
    r, v = row(paths, "cancelled", day="20190402")
    reads = {"a": measurement(token=B), "b": measurement("20190402", title="cancelled")}
    result = compare(r, "interim", v, paths, reads, {})
    assert result["first"] == "different" and result["match"] == result["last"] == "same"
    assert result["before"] == 1 and "marked" in result["flags"] and "versions" in result["flags"]


def test_unmatched_and_distinct_uses():
    r, v = row([], "absent")
    a = compare(r, "interim", v, [], {}, {})
    assert a["match"] == a["last"] == "absent" and a["supplemental"] == "unresolved"
    assert distinct([a, a]) == [a]
    with pytest.raises(DataQualityError):
        distinct([a, dict(a, amount=B)])
    with pytest.raises(DataQualityError):
        compare(r, "interim", dict(v, issuer="000002"), [], {}, {})


def test_no_rounding_or_silent_preference_for_lead():
    item = dict(code=C, publication=D, terms={P: dict(layout="rounded", display=A, step_fen=10000)})
    assert additional(C, P, D, A, ["p"], {"p": item})[0] == "rounded_only"
    assert additional(C, P, D, B, ["p"], {"p": item})[0] == "unresolved"
    rev = dict(item, terms={P: dict(layout="summary", value=A)})
    bad = dict(item, terms={P: dict(layout="summary", value=B)})
    assert additional(C, P, D, A, ["q"], {"q": rev})[0] == "same"
    assert additional(C, P, D, A, ["p", "q"], {"p": rev, "q": bad})[0] == "conflict"
    with pytest.raises(DataQualityError):
        additional(C, P, T, A, ["p"], {"p": rev})
