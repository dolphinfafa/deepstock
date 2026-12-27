"""Keep all feasible counterparts, excluding periods whose resolution cannot explain an issuer-month."""
from scripts.report_cn_printed_earlier_evidence import estimate


def test_complete_requirements_and_no_duplicate_supplement_for_already_linked_issuer():
    files = {k: {"source": k} for k in "xyz"}
    pending = [{"pending": ["A"]}, {"pending": ["A", "B"]}, {"pending": ["B", "C"]},
               {"pending": ["D", "C"]}]
    completed = dict(accepted=True, possible=False, missing=[])

    def possible(k):
        return dict(accepted=False, possible=True, missing=[k])

    options = {"A": {"1": completed, "2": possible("z")}, "B": {"1": possible("x"), "2": possible("y")},
               "C": {"1": dict(accepted=False, possible=False)}, "D": {"1": possible("z")}}
    r = estimate({"files": files, "cases": pending}, options)
    assert r["confirmed"] == {"A": ["1"]}
    assert r["earlier"] == pending[:1] and r["potential"] == pending[1:2]
    assert set(r["requests"]) == {"x", "y"}
