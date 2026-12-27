from copy import deepcopy
import json

import pytest

from deepstock.data.store import DataQualityError
from scripts import cn_dated_evidence as papers, report_cn_dated_repairs as ledger


CODE = "001872.SZ"
CUT = "20180531"
PATH = "finalpage/2018-04-27/123456.PDF"
DIGEST = "b" * 64
TOKEN = "c" * 64


def test_historical_symbol_and_earlier_partner_cannot_be_inferred_from_a_later_file():
    pdf = papers.document(PATH, "20180427", DIGEST, [6, 1])
    ref = dict(issued="20170112")
    args = (CODE, CUT, "20180331", "20180427", TOKEN, "checked")
    record = papers.fact(*args, [pdf], [ref])
    assert record["code"] == "000022.SZ" and record["citations"][0]["pages"] == [1, 6]
    for date in ("20180427", "20180501", CUT):
        with pytest.raises(DataQualityError):
            papers.fact(*args, [pdf], [dict(issued=date)])
    with pytest.raises(DataQualityError):
        papers.fact(*args, [pdf, dict(pdf, issued=CUT)])
    with pytest.raises(DataQualityError):
        papers.fact(*args, [])


def test_repeated_page_wrong_hash_date_and_arbitrary_path_are_not_public_references():
    for values in ((PATH, "20180427", DIGEST, [1, 1]), (PATH, "20180427", DIGEST, [2, 0]),
                   (PATH, "20180427", "?", [1, 2]), (PATH, "20180428", DIGEST, [1, 2]),
                   ("../" + PATH, "20180427", DIGEST, [2, 8])):
        with pytest.raises(DataQualityError):
            papers.document(*values)


def test_two_partial_readers_never_combine_into_a_pair():
    spec = dict(digest=DIGEST, token=TOKEN, prior=[1, 2], named=[1, 2])
    reading = dict(source=DIGEST, clean=True, old=[1], fresh=[2])
    manual = dict(items={PATH: dict(source=DIGEST, digest=TOKEN, checks={"1": [], "2": []}, reason="single")})
    fresh = dict(records={PATH: reading})
    assert papers.repeated_pages(PATH, spec, fresh, manual) == ([1, 2], "manual_single")
    reading.update(fresh=[1, 2])
    assert papers.repeated_pages(PATH, spec, fresh, manual) == ([1, 2], "fresh")
    reading.update(clean=False)
    assert papers.repeated_pages(PATH, spec, fresh, manual)[1] == "manual_single"
    manual["items"][PATH]["digest"] = "a" * 64
    with pytest.raises(DataQualityError):
        papers.repeated_pages(PATH, spec, fresh, manual)


def test_earlier_comparative_can_only_support_the_original_missing_role():
    current = [["current", "20180331", "20180427", TOKEN], ["annual", "20171231", None, None],
               ["interim", "20170331", "20170420", TOKEN]]
    terms = [r + ["feed", None] for r in current]
    terms[1] = ["annual", "20171231", "20180307", TOKEN, "prior_original", "20180307"]
    assert ledger.check_terms(CUT, current, terms, None) == ["prior_original"]
    for pos, field, bad in ((0, 4, "prior_original"), (1, 1, "20161231"), (1, 2, CUT),
                            (2, 3, "a" * 64), (1, 4, "unavailable")):
        changed = deepcopy(terms)
        changed[pos][field] = bad
        with pytest.raises(DataQualityError):
            ledger.check_terms(CUT, current, changed, None)


def test_query_uses_dated_alias_and_never_emits_raw_income_or_supplementary_fingerprints(monkeypatch):
    original = [["current", "20171231", "20180427", TOKEN, ["1"], None, None]]
    versions = {DIGEST: [CODE, {"joined": original}, None, None]}
    stream = dict(versions=versions)
    pdf = papers.document(PATH, "20180427", DIGEST, [1, 9])
    fact = papers.fact(CODE, CUT, "20171231", "20180427", TOKEN, "checked", [pdf])
    item = [DIGEST, {"current": fact}]
    sha = ledger.pin(item)
    receipt = dict(code=CODE, exchange_code="000022.SZ", cutoff=CUT, history="advanced_period", status="review",
                   strong_columns=None, evidence=sha, cautions=[])
    packet = dict(records=[receipt], references={sha: item})
    monkeypatch.setattr(ledger, "STREAM", ledger.pin(stream))
    monkeypatch.setattr(ledger, "REGISTER", ledger.pin(packet))
    selected = ledger.explain(packet, stream, CODE, CUT)
    assert selected == ledger.explain(packet, stream, "000022.SZ", CUT)
    assert TOKEN not in json.dumps(selected) and selected["public"]["current"]["citations"] == [pdf]
    for code, cut in (("600087.SH", CUT), (CODE, "20180629"), (CODE, "20210129")):
        with pytest.raises(DataQualityError):
            ledger.explain(packet, stream, code, cut)
    stream["versions"][DIGEST][1]["joined"][0][2] = CUT
    with pytest.raises(DataQualityError):
        ledger.explain(packet, stream, CODE, CUT)


def test_duplicate_and_unavailable_dates_fail_before_assembly():
    row = dict(code=CODE, cut=CUT)
    with pytest.raises(DataQualityError):
        ledger.keyed([row, row], "code", "cut")
    with pytest.raises(DataQualityError):
        ledger.record(CODE, CUT, "new_gap", dict(group="same_day"), dict(warnings=[], trailing_sha256=TOKEN))
