"""Use ordered response edges and CIK joins. Never infer a filing withdrawal from a shorter response."""
import pytest

from scripts.report_sec_pilot_delivery import DataQualityError
from scripts.report_us_feed_issuers import boundary, compare, group, overlap, review_one


def filing(key, cik):
    return key, "8-K", cik, "url" + key


def test_ordered_suffix_explains_a_lost_party():
    before = [filing("x" + str(n), n+1) for n in range(98)] + [filing("shared", 21), filing("shared", 22)]
    after = [filing("new", 42)] + before[:-1]
    assert overlap(before, after) == 99
    audit = boundary(before, after, "shared")
    assert audit["edge"] and audit["before"] == [[98, 21], [99, 22]] and audit["after"] == [[99, 21]]
    after[2], after[3] = after[3], after[2]
    assert not boundary(before, after, "shared")["edge"]


def test_interleaved_parties_and_distinct_changes():
    old = [filing(str(i), i+1) for i in range(100)]
    old[95], old[97] = filing("joint", 12), filing("joint", 13)
    new = [filing("incoming" + str(i), 100+i) for i in range(3)] + old[:97]
    assert boundary(old, new, "joint")["after"] == [[98, 12]]
    assert boundary(old, new, "joint")["retained"] == 97
    with pytest.raises(DataQualityError, match="membership"):
        boundary(old, new, "90")
    with pytest.raises(DataQualityError, match="size"):
        overlap(old, [new[0]]*100)


@pytest.mark.parametrize("reported, check", [
    (None, "absent"), ([2, 1], "exact"), ([2], "missing"), ([1, 2, 3], "extra"),
    ([3, 4], "different"), ([1, 1, 2], "duplicate"),
])
def test_header_is_reference(reported, check):
    assert compare([1, 2], reported) == check
    with pytest.raises(DataQualityError, match="header"):
        compare([1, 1], reported)


def test_index_only_and_no_stored_links():
    header = dict(filer_ciks=[1, 2], capture_raw_sha256="evidence")
    note = dict(source="daily_only", header="unparsed", sample=None)
    discovery = dict(first="daily_index", observed={"daily_index": "time"})
    parties = [[i, "daily_index"] for i in (1, 2)]
    rec = review_one(header, note, discovery, [1, 2], None, parties, None, [])
    assert rec["checks"]["index"] == rec["checks"]["database"] == "exact"
    assert rec["checks"]["first"] == "absent"
    assert group([rec])["events"] == 0
    with pytest.raises(DataQualityError, match="Channel"):
        review_one(header, note, discovery, None, None, parties, None, [])
    with pytest.raises(DataQualityError, match="Stored"):
        review_one(header, note, discovery, [1, 2], None, parties, None, [[1, "x", "y"]])
