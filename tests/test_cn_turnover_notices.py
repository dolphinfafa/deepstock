import pytest

from deepstock.data.store import DataQualityError
from scripts.report_cn_turnover_notices import classification

ISSUED = {
    "57071157": dict(code="000901", published="20090919"),
    "63850640": dict(code="002563", published="20140416"),
    "1200687041": dict(code="002563", published="20150311"),
    "1207851921": dict(code="002862", published="20200523"),
    "1208196082": dict(code="002862", published="20200819"),
}


@pytest.mark.parametrize("code,day,label", [
    ("000901", "20100104", "historical_share_table"),
    ("002563", "20140416", "not_yet_public"),
    ("002563", "20140417", "registered_restriction"),
    ("002563", "20150311", "registered_restriction"),
    ("002563", "20150312", "past_release"),
    ("002862", "20200528", "before_distribution"),
    ("002862", "20200529", "distribution_only"),
    ("002862", "20200819", "distribution_only"),
    ("002862", "20200820", "two_classifications"),
])
def test_effective_and_disclosure_days_remain_separate(code, day, label):
    assert classification(code + ".SZ", day, ISSUED) == label


def test_release_identity_and_day_cannot_drift():
    for changes in [{"63850640": dict(code="000901", published="20140416")},
                    {"1200687041": dict(code="002563", published="20150312")}]:
        with pytest.raises(DataQualityError):
            classification("002563.SZ", "20150312", {**ISSUED, **changes})
