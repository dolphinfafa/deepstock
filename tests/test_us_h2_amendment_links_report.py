"""Preserve several amendments for one original without counting it twice."""
import pytest

from deepstock.data.store import DataQualityError

from scripts.report_us_h2_amendment_links import join


ORIGIN = dict(evidence=dict(filing="a", later=[dict(amendment=True, days=1, source="one"),
                                             dict(amendment=True, days=6, source="two")]),
              assignments=[dict(office="cfo", direct=False)])
ROW = dict(filing="a", links=[dict(source=v, flags=dict(same_day=False)) for v in ("one", "two")])


def test_multiple_amendments():
    result = join(ORIGIN, ROW)
    assert len(result["assignment"]) == 1 and len(result["flags"]) == 2


@pytest.mark.parametrize("changes", [
    dict(filing="b"), dict(links=ROW["links"][1:]), dict(links=ROW["links"][::-1]),
    dict(links=[dict(source="one", flags=dict(same_day=True)), ROW["links"][1]]),
])
def test_identity_and_sequence_guard(changes):
    with pytest.raises(DataQualityError):
        join(ORIGIN, dict(ROW, **changes))
