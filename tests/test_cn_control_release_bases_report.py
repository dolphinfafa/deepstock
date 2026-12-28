"""Publication chronology and monthly use counts are separate from admission."""
import pytest

from deepstock.data.store import DataQualityError

from scripts.report_cn_control_release_bases import group, month, relative


@pytest.mark.parametrize("values,label", [
    ([], "unresolved"), (["later", "later"], "later"), (["same_day", "later"], "same_day"),
    (["same_day", "earlier", "later"], "earlier"),
])
def test_chronology(values, label):
    assert group(values) == label
    with pytest.raises(DataQualityError):
        group(["estimated"])


def test_first_subsequent_day():
    assert relative("20130308", "20130309") == "later"
    assert relative("20130311", "20130309") == "earlier"


def test_overlapping_long_and_short_clocks():
    original = dict(issuer="issuer", cutoff="20130329", normal=True, original={"cutoff_issuer": False},
                    paired=True, window=[[0, 249], [1, 20], [2, 19], [3, 0]])
    links = ["later", "unresolved", "earlier", "later"]
    details = month(original, links)
    assert details["clocks"]["later"] == [2, 1, 1]
    assert details["clocks"]["unresolved"] == [1, 0, 0]
    assert details["clocks"]["earlier"] == [1, 1, 0]
    for bad in [[0, 250], [-1, 0], [4, 3], [0, -1]]:
        with pytest.raises(DataQualityError):
            month(dict(original, window=[bad]), links)
