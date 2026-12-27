"""A missing original value and a conditionally supported observation remain separate states."""
import numpy as np
import pytest

from deepstock.data.store import DataQualityError
from scripts import report_cn_activity_review as review


def sample():
    def row(*values):
        return np.array([values], dtype=np.int16)
    counts = dict(outside=row(1, 0, 0, 0, 0, 0), invalid_basic=row(0, 1, 0, 0, 0, 0),
                  listing_gap=row(0, 0, 1, 2, 0, 0), quoted_positive=row(7, 5, 0, 2, 0, 3),
                  quoted_zero=row(0, 0, 0, 0, 0, 1))
    flags = {k: row(0, 0, 0, 0, 0, 0) for k in
             ("unmeasured", "bar_under_master", "basic_under_master", "float", "total", "rate", "withheld")}
    flags["bar_under_master"][0, 3] = 1
    flags["rate"][0, 5] = 2
    flags["total"][0, 5] = 1
    flags["withheld"][0, 3] = 1
    p = row(1, 1, 1, 1, 1, 1).astype(bool)
    earlier = dict(separate_failures=~p, complete=row(0, 0, 0, 0, 1, 1).astype(bool))
    return counts, flags, p, earlier


def test_complete_and_positive_unions_are_distinct():
    counts, checks, p, earlier = sample()
    flags = review.flags_for(counts, checks)
    before = review.classify(counts, earlier, ~p, p)
    after = review.classify(counts, earlier, counts["listing_gap"] > 0, p)
    assert before["suspension"].sum() == 2 and before["no_positive"].sum() == 1
    assert after["suspension"].sum() == 0 and after["no_positive"].sum() == 2
    a, grid = review.joint(after, flags, p)
    assert a == {"prelisting": 1, "invalid": 1, "no_positive": 2,
                 "with_positive+identity+withheld": 1, "with_positive+rate+quoted_zero+capital": 1}
    assert grid != review.joint(before, flags, p)[1]
    r = review.overlap(after, flags, p)
    assert r["union"] == 2 and r["also_cap"] == 2 and r["any_five"] == 2
    assert review.overlap(before, flags, p)["union"] == 1
    assert counts["listing_gap"].sum() == 3


@pytest.mark.parametrize("case", ["overlap", "unsupported", "lost", "unmeasured", "extra", "class"])
def test_never_resolve_uncorroborated_or_wrong_status(case):
    counts, flags, p, earlier = sample()
    add = ~p
    if case == "overlap":
        counts["outside"][0, 2] = 1
    if case == "lost":
        earlier["complete"][0, 4] = False
    if case == "unsupported":
        add[0, 0] = True
    if case == "unmeasured":
        flags["unmeasured"][0, 1] = 1
    if case == "extra":
        p[0, 2] = False
        add[0, 2] = True
    with pytest.raises(DataQualityError):
        marks = review.flags_for(counts, flags)
        parts = review.classify(counts, earlier, add, p)
        if case == "class":
            parts["invalid"][0, 1] = False
        review.joint(parts, marks, p)


def suspension():
    r = dict(width=20, code="A", day="20180131", slots=1, quoted=True,
             outcome=dict(daily_issuer="missing", cutoff_issuer="positive"),
             pending=dict(daily_issuer=["20180112"], cutoff_issuer=[]), supported=dict(daily_issuer=0, cutoff_issuer=1))
    term = dict(symbol="A", day="20180112", original="20180112", strict="20180112", effective="20180112")
    return r, term


def test_pending_clocks_and_no_gap_manipulation():
    row, term = suspension()
    published = {"exceptions": [term]}
    traces, result = review.clock_trace([row, dict(row, width=250)], published)
    assert result[0]["quoted"] == 2 and len(traces[0]["events"]) == 2
    for bad in (dict(term, effective="20180113"), dict(term, strict="20180111"), dict(term, strict="20180131")):
        with pytest.raises(DataQualityError):
            review.clock_trace([row], dict(exceptions=[bad]))
    with pytest.raises(DataQualityError):
        review.clock_trace([row, row], published)


def test_missing_duplicate_or_changed_restoration_rejected():
    row, _ = suspension()
    population = np.array([[True]])
    def check(rows):
        return review.restore(["20180131"], [["A"]], [0], rows, 20,
                              dict(listing_gap=np.array([[1]]), quoted_positive=np.array([[2]])), population)
    result = check([row])
    assert not result["original"][0, 0] and not result["daily_issuer"][0, 0] and result["cutoff_issuer"][0, 0]
    for altered in ([], [row, row], [dict(row, slots=2)],
                    [dict(row, outcome=dict(row["outcome"], cutoff_issuer="no_positive"))]):
        with pytest.raises(DataQualityError):
            check(altered)


def test_positive_shorter_and_zero_longer_is_impossible():
    counts, flags, p, earlier = sample()
    parts = review.classify(counts, earlier, ~p, p)
    marks = review.flags_for(counts, flags)
    short = {k: parts for k in review.MODES}
    groups = {k: p for k in review.PROFILES}
    a = review.compare_lengths(short, short, {20: marks, 250: marks}, groups)
    assert a["original"]["mature"]["suspension/suspension"] == 2
    wrong = {k: dict(parts, no_positive=parts["with_positive"], with_positive=parts["no_positive"])
             for k in review.MODES}
    with pytest.raises(DataQualityError):
        review.compare_lengths(short, wrong, {20: marks, 250: marks}, groups)
