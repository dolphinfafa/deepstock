"""Check breaks, effective days and exact archived class agreements."""
import pytest

from deepstock.data.store import DataQualityError
from scripts.cn_paired_fiscal_counts import claims
from scripts.report_cn_paired_fiscal_counts import episodes, history, marks


def test_no_inference_beyond_calendar():
    dates = ["11", "13", "16"]
    assert marks(dates, "10") == marks(dates, "17") == {}
    assert marks(dates, "13") == dict(previous="11", same="13", following="16")
    assert marks(dates, "15") == dict(previous="13", following="16")
    assert marks(dates, "16") == dict(previous="13", same="16")


def test_only_runs_of_actual_true_count():
    assert episodes(enumerate([False, True, True, None, True, 1])) == [[1, 2, 2], [4, 4, 1]]


def test_same_issued_cannot_override_a_changed_float():
    v = dict(issued=150, limited=50, open=100)
    tag = claims("1207408953", "601126", [v, v])["closing"]
    source = [["11", 95, 150, "valid"], ["12", 100, 150, "valid"], ["13", None, None, "missing"],
              ["16", 100, 150, "valid"]]
    def run(s):
        return history(s, "1207408953", "601126", "closing", tag, {"release": "12"}, {"trial": [90, 100]})
    data = run(source)
    assert data["intervals"] == [["12", "12", 1], ["16", "16", 1]]
    assert data["missing"] == 1
    win = data["landmarks"]["release"]
    assert win["previous"] == ["11", ["issued"]] and win["following"] == ["13", None]
    assert data["target_checks"]["open"]["positions"]["trial"]["exact"] is True
    with pytest.raises(DataQualityError):
        run(source + source[-1:])
