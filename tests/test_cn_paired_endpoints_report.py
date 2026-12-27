"""A coinciding broad group cannot decide a narrow turnover interval."""
from scripts.report_cn_paired_endpoints import BUCKET, MAX_BINS, bound, cross, imprint


def key(v):
    return imprint("600000", "20170406", "22", "after", "open", v)


def test_boundaries_and_large_sets():
    ref = key(BUCKET * 5)
    assert bound(key, ref, None) == "unbounded"
    assert bound(key, ref, [9, 8]) == "empty"
    assert bound(key, ref, [1, BUCKET * MAX_BINS]) == "wide"
    assert bound(key, ref, [1, BUCKET * 4]) == "outside"
    assert bound(key, ref, [1, BUCKET * 6]) == "inside"
    assert bound(key, ref, [BUCKET * 5 + 1, BUCKET * 5 + 2]) == "boundary"


def test_exact_comparison_is_not_derived_from_buckets():
    spans = {"narrow": [400000, 400002], "wide": [399999, 400010]}
    exact = cross(key, key(400004), {"issued": 400004, "other": 400001}, spans)
    assert exact["equal"] == ["issued"]
    assert exact["positions"]["narrow"] == dict(exact=False, band="boundary")
    assert exact["positions"]["wide"]["exact"] is True
    unknown = cross(key, key(400004), {"issued": 400001}, spans)
    assert unknown["positions"]["narrow"] == dict(exact=None, band="boundary")
