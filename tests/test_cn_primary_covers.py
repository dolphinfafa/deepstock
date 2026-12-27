"""Coverage windows include the oldest acceptable day and exclude the subject's own date."""
from datetime import date, timedelta

from scripts.cn_primary_covers import covered


def test_fully_observed_period_excludes_uncovered_same_issuer_days():
    item = dict(day="20171025", code="600123")
    cutoff = date.fromisoformat(item["day"])
    older = (cutoff-timedelta(days=550)).strftime("%Y%m%d")
    earlier = (cutoff-timedelta(days=551)).strftime("%Y%m%d")
    assert covered(item, [["600123", "20150101", earlier], ["600123", "20171025", "20171224"]])
    assert covered(item, [["600321", older, "20171028"]])
    assert not covered(item, [["600123", earlier, older]])
    assert not covered(item, [["600123", "20171024", "20171024"]])
