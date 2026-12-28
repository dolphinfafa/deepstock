from hashlib import sha256

import pytest

from deepstock.data.store import DataQualityError
from scripts.report_sec_navigation import assess, navigation
from scripts.report_sec_periodic_quarterly_boundaries import (
    check_stage, compare, destinations, first_pass, first_printed, pin, running_headers, tally,
)
from scripts.report_sec_periodic_sections import extract, headings, structural


def filing(*, header, prefix="", title="Risk Factors", extra="", back="index", newline=True):
    line = "<br>" if newline else ""
    data = ('<div id="index">Quarterly Index</div><a href="#risk">'+title+'</a>'
            '<a href="#sales">Unregistered Sales of Equity Securities</a>'
            '<a href="#next">Other Information</a><div>'+"preface "*20+
            '</div><div id="risk">'+prefix+line+'Item 1A. Risk Factors</div><div>'+"detail "*220+
            '</div><div id="sales">'+header.replace("#index", "#"+back)+extra+line+
            'Item 2. Unregistered Sales of Equity Securities</div><div>None.</div>'
            '<div id="next">Item 5. Other Information</div>')
    text = structural(data)["text"]
    section = {k: extract(text, headings(text), "10-Q", k) for k in ("risk", "mdna")}
    section.update(form="10-Q", normalized_sha256=sha256(text.encode()).hexdigest())
    nav = assess(data, text, section)
    return (*navigation(data), text, section, nav)


HEADER = '<a href="#index">Table of Contents</a>'
SPLIT = '<a href="#index">Table of</a><a href="#index">Contents</a>'


@pytest.mark.parametrize("section", [HEADER, SPLIT, SPLIT.replace("Table of</a>", "Table</a>").replace(
    ">Contents", ">of Contents")])
def test_exact_running_header(section):
    args = filing(header=section)
    single = compare(*args, split=False)
    proposed = compare(*args)
    assert single["gain"] == (section == HEADER)
    assert proposed["status"] == "long" and proposed["gain"] and proposed["gap"] > 0
    assert proposed["original"]["end_item"] == "5" and proposed["printed"]["item"] == "2"
    assert proposed["revised"]["end_item"] == "2"
    assert proposed["digest"] == single["digest"]
    trace = [dict(proposed, single=single, cik=1)]
    assert tally(trace)["recovered"] == 1
    assert first_pass(trace) == [dict(single, cik=1)]
    check_stage(trace, pin(first_pass(trace)))
    with pytest.raises(DataQualityError):
        check_stage(trace, "unverified")


def test_two_headers_and_initially_precise_anchors():
    restored = compare(*filing(header=HEADER, prefix=HEADER))
    assert restored["original"]["status"] == "imprecise_target" and restored["gain"]
    assert len(restored["moved"]) == 2
    prior = compare(*filing(header=""))
    assert not prior["different"] and prior["original"]["status"] == "both"


@pytest.mark.parametrize("options", [
    {"header": "Table of Contents"}, {"header": HEADER, "back": "unknown"},
    {"header": HEADER, "back": "next"}, {"header": HEADER, "title": "27"},
    {"header": HEADER, "extra": "unaudited"}, {"header": "45"+HEADER},
    {"header": SPLIT.replace("#index", "#next", 1)}, {"header": HEADER+HEADER},
    {"header": HEADER.replace("Contents", "Content")}, {"header": SPLIT.replace("</a><a", "</a>3<a")},
])
def test_skip_no_prose_numbers_or_conflicting_targets(options):
    result = compare(*filing(**options))
    assert not result["gain"]


def test_duplicate_targets_and_unbounded():
    stream, ids, links, *_ = filing(header=HEADER)
    ids["index"].append(3)
    assert destinations(stream, ids, links)[1] == []
    assert first_printed("Item 2.", {"words": None}) is None
    assert list(running_headers([], split=True)) == []


def test_intervening_typed_item_blocks_a_manually_extended_body():
    t = "details\nItem 2. Unregistered Sales of Equity Securities\nnone\nItem 5. Other information"
    with pytest.raises(DataQualityError):
        first_printed(t, {"words": 200, "start": 0, "stop": t.index("Item 5")})


def test_shift_cannot_replace_an_already_confirmed_later_section():
    with pytest.raises(DataQualityError, match="previously verified boundary"):
        compare(*filing(header=HEADER, newline=False))
