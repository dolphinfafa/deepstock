"""Synthetic multi-line title, page break, ownership and strict prior evidence controls."""
from copy import deepcopy

import pytest

from deepstock.data.store import DataQualityError
from scripts import cn_statement_captions as cap
from scripts import report_cn_caption_controls as controls
from scripts import report_cn_statement_captions as batch
from scripts.report_cn_correction_evidence import amount


PERIOD = "20190930"
NAME = "\u7532\u4e59\u80a1\u4efd\u6709\u9650\u516c\u53f8"
FIRST = ["\u9879\u76ee", "\u672c\u671f\u91d1\u989d(7-9\u6708)", "\u4e0a\u671f\u91d1\u989d(7-9\u6708)", "\u5e74\u521d\u81f3\u62a5\u544a\u671f\u671f\u672b\u91d1\u989d(1-9\u6708)", "\u4e0a\u5e74\u5e74\u521d\u81f3\u62a5\u544a\u671f\u671f\u672b\u91d1\u989d(1-9\u6708)"]


def fixture(*, times=(), unit="\u5355\u4f4d:\u5143\u5e01\u79cd:\u4eba\u6c11\u5e01", sales="full", labels=FIRST, shift=0, page=False,
            loss=False, duplicate=False, missing=False, changed=False, order=False, minus="-", other="", attached=False):
    offsets = [200, 350, 505, 690]

    def numbers(a, b, d=0):
        return [(x, f"{v:,.2f}".replace("-", minus)) for x, v in zip(offsets, (a+d, b, a, b), strict=True)]

    def row(title, a, b):
        return [(40, title), *numbers(a, b)]

    opening = [[(40, "\u5408\u5e76\u5229\u6da6\u8868")], *[[(40, s)] for s in times], [(40, "\u7f16\u5236\u5355\u4f4d:" + NAME)], [(40, unit)]]
    enough = [[(40, labels[0]), *zip(offsets, labels[1:], strict=True)]]
    full = row("\u4e00\u3001\u8425\u4e1a\u603b\u6536\u5165", 2200, 1000)
    choices = {
        "full": [full],
        "around": [[(40, "\u4e00\u3001\u8425\u4e1a\u603b\u6536")], numbers(2200, 1000), [(40, "\u5165")]],
        "after": [row("\u4e00\u3001\u8425\u4e1a\u603b", 2200, 1000), [(40, "\u6536\u5165")]],
        "before": [[(40, "\u4e00\u3001\u8425\u4e1a\u603b\u6536")], row("\u5165", 2200, 1000)],
        "extra": [row("\u4e00\u3001\u8425\u4e1a\u603b\u6536", 2200, 1000), [(40, "\u5e94\u6536")], [(40, "\u5165")]],
        "amount": [row("\u4e00\u3001\u8425\u4e1a\u603b\u6536", 2200, 1000), row("\u5165", 700, 1)],
        "later": [row("\u4e00\u3001\u8425\u4e1a\u603b\u6536", 2200, 1000), [(280, "\u5165")]],
    }
    net = [(40, "\u4e94\u3001\u51c0\u5229\u6da6"), *numbers(1100, -22, int(changed))]
    parent = row("\u5f52\u5c5e\u4e8e\u6bcd\u516c\u53f8\u6240\u6709\u8005\u7684\u51c0\u5229\u6da6", 1000, -20)
    minority = row("\u5c11\u6570\u80a1\u4e1c\u635f\u76ca", 100, -2) if not missing else [(40, "\u5c11\u6570\u80a1\u4e1c\u635f\u76ca")]
    final = [net]
    if loss:
        final.extend([[(40, "(\u51c0\u4e8f\u635f\u4ee5")], [(40, "\u201c-\u201d\u53f7\u586b\u5217)")]])
    if order:
        final.extend([[(40, "(\u4e00)\u6309\u7ecf\u8425\u6301\u7eed\u6027\u5206\u7c7b")], row("1.\u6301\u7eed\u7ecf\u8425\u51c0\u5229\u6da6", 1100, -22),
                      [(40, "2.\u7ec8\u6b62\u7ecf\u8425\u51c0\u5229\u6da6")], [(40, "(\u4e8c)\u6309\u6240\u6709\u6743\u5f52\u5c5e\u5206\u7c7b")]])
    if other:
        final.append([(40, other)])
    final.append(parent)
    final.append(minority)
    if duplicate:
        final.append(parent)
    sheets = {3: opening + enough + choices[sales], 4: final}
    if page:
        sheets = {3: opening + [[(240, "3/12")]],
                  4: [[(200, "2019\u5e74\u7b2c\u4e09\u5b63\u5ea6\u62a5\u544a")]] + enough + choices[sales] + final}
    result = {}
    for n, lines in sheets.items():
        native, layout = [], []
        for j, line in enumerate(lines):
            y = 705-j*23
            for x, text in line:
                native.extend([x+5*l, y+3, glyph] for l, glyph in enumerate(text))
                if attached and x == offsets[-1] and line == parent:
                    layout[-1][-1] += text
                else:
                    layout.append([x + (shift if line == parent and x == offsets[1] else 0), y, text])
        result[n] = dict(pdfium=native, pypdf=layout)
    return result


@pytest.mark.parametrize("sales", ["full", "around", "after", "before"])
@pytest.mark.parametrize("page", [False, True])
def test_dates_embedded_in_both_period_pairs(sales, page):
    trial = cap.check(fixture(sales=sales, page=page), PERIOD, "period")
    assert trial["result"] == "exact" and trial["embedded"]
    assert trial["wrapped"] == (sales != "full") and trial["turned"] == page
    assert trial["issuer"] == cap.pin(NAME)
    assert trial["printed"] == [amount(100000), amount(-2000)] and not any(trial["residual"])


def test_wrapped_label_and_explicit_date():
    trial = cap.check(fixture(times=["2019\u5e741\u20149\u6708"], sales="around", order=True, loss=True), PERIOD, "no_sales")
    assert trial["result"] == "exact" and trial["wrapped"] and not trial["embedded"]


@pytest.mark.parametrize("opts", [
    {"unit": "\u5355\u4f4d:\u4e07\u5143\u5e01\u79cd:\u4eba\u6c11\u5e01"}, {"unit": "\u5355\u4f4d:\u5143"}, {"unit": "\u5355\u4f4d:\u5143\u5e01\u79cd:\u7f8e\u5143"},
    {"times": ["2019\u5e747-9\u6708"]}, {"times": ["2018\u5e741-9\u6708"]}, {"times": ["2019\u5e741-9\u6708"]*2},
    {"times": ["2019\u5e741-9\u6708"]}, {"sales": "amount"}, {"sales": "extra"}, {"sales": "later"},
    {"labels": FIRST[:3] + FIRST[3:][::-1]}, {"labels": FIRST[:3] + ["\u5e74\u521d\u81f3\u62a5\u544a\u671f\u671f\u672b\u91d1\u989d", FIRST[4]]},
    {"shift": 14}, {"duplicate": True}, {"missing": True}, {"changed": True}, {"attached": True},
    {"other": "\u5408\u5e76\u524d\u51c0\u5229\u6da6"}, {"other": "\u8bf4\u660e"}, {"minus": "\u2212"}, {"minus": "+"},
])
def test_unconfirmed_sales_units_durations_and_signs_never_supply_values(opts):
    result = cap.check(fixture(**opts), PERIOD, "period")
    assert result["result"] != "exact" and "printed" not in result


def test_one_reader_cannot_borrow_the_other_readers_column_positions():
    points = fixture()
    other = points[3]["pypdf"]
    band = next(y for _, y, t in other if t == FIRST[0])
    terms = [r for r in other if r[1] == band]
    assert len(terms) == 5
    for r in terms:
        other.remove(r)
    other.append([40, terms[0][1], "".join(r[2] for r in terms)])
    assert cap.check(points, PERIOD, "period")["result"] == "reader_header"


@pytest.mark.parametrize("foot,head,n", [
    ("2/12", "2019\u5e74\u7b2c\u4e09\u5b63\u5ea6\u62a5\u544a", 4), ("3/3", "2019\u5e74\u7b2c\u4e09\u5b63\u5ea6\u62a5\u544a", 4),
    ("3/12", "2018\u5e74\u7b2c\u4e09\u5b63\u5ea6\u62a5\u544a", 4), ("3/12", "2019\u5e74\u534a\u5e74\u5ea6\u62a5\u544a", 4),
    ("3/12", "2019\u5e74\u7b2c\u4e09\u5b63\u5ea6\u62a5\u544a", 5), ("", "", 4),
])
def test_page_turn_cannot_jump_or_change_running_year(foot, head, n):
    before = dict(page=3, text=foot)
    after = dict(page=n, text=head)
    assert cap.across_pages(3, [before, after, dict(page=n, text="x")], PERIOD) is None


def test_other_period_has_no_inferred_time():
    assert cap.check(fixture(), "20190630", "period")["result"] == "unstated_period"
    with pytest.raises(DataQualityError):
        cap.check(fixture(), PERIOD, "matched")


def test_same_captions_cannot_erase_previous_precision_or_annual_controls():
    original = {str(i): dict(status="period") for i in range(5)}
    units = {str(i): dict(result=v) for i, v in enumerate(("exact", "coarse", "precision", "allocation", "duration"))}
    assert list(batch.select(original, units)) == ["4"]
    broken = deepcopy(original)
    broken["4"].update(pair=["a", "b"])
    with pytest.raises(DataQualityError):
        batch.select(broken, units)


def prior():
    old = dict(legal="name", code="600001", period="20180930", stamp="20181031", label="unmarked",
               complete=True, publisher="direct")
    candidates = {"first": old, "second": dict(old, period="20181231", stamp="20190325")}
    paper = dict(old, period=PERIOD, stamp="20191030", publisher="earlier", anchors=list(candidates))
    return paper, candidates


def test_restricted_preparer_requires_two_independent_periods_and_only_known_issuers():
    doc, anchors = prior()
    identities = controls.unique_codes(anchors)
    assert controls.confirmed(doc, "name", anchors, identities)
    assert not controls.confirmed(doc, None, anchors, identities)
    assert not controls.confirmed(doc, "other", anchors, identities)
    assert not controls.confirmed(dict(doc, anchors=["first"]), "name", anchors, identities)
    identities["name"]["600002"] = "20191031"
    assert controls.confirmed(doc, "name", anchors, identities)
    identities["name"]["600002"] = "20190130"
    assert not controls.confirmed(doc, "name", anchors, identities)


@pytest.mark.parametrize("changed", [
    {"stamp": "20191030"}, {"period": PERIOD}, {"label": "revised"}, {"code": "600002"},
    {"complete": False}, {"publisher": "earlier"}, {"legal": "other"},
])
def test_restricted_preparer_rechecks_all_anchors(changed):
    doc, anchors = prior()
    identities = controls.unique_codes(anchors)
    anchors["first"].update(changed)
    with pytest.raises(DataQualityError):
        controls.confirmed(doc, "name", anchors, identities)
