from datetime import date, timedelta

import httpx
import pytest

from deepstock.data.store import DataQualityError

from scripts.report_cn_monthly_listing_directory import (
    API, LISTING, MAXIMUM, ROOT, SEARCH, check, compact, dates, params, pin, read, size, windows,
)


def test_missing_dates_frozen_and_nonoverlapping():
    rows = windows()
    assert len(rows) == 151 and pin(rows) == SEARCH
    keys = [d for a, b in rows for d in dates(a, b)]
    assert len(set(keys)) == len(keys) == 1974


def test_split_after_sixteen_dates_and_at_gap():
    days = [(date(2011, 1, 1)+timedelta(days=k)).isoformat() for k in [*range(17), 20]]
    assert compact(days[::-1]) == [
        ["2011-01-01", "2011-01-16"], ["2011-01-17", "2011-01-17"], ["2011-01-21", "2011-01-21"],
    ]


@pytest.mark.parametrize("total,seen,prior,actual", [(0, 0, None, 0), (31, 0, None, 30), (31, 30, 31, 1)])
def test_expected_page(total, seen, prior, actual):
    assert size(dict(totalAnnouncement=total, announcements=[{}]*actual), seen, prior) == (total, actual)


@pytest.mark.parametrize("total,seen,prior,actual", [
    (1, 0, None, 0), (0, 0, None, 1), (True, 0, None, 1), (-1, 0, None, 0),
    (961, 0, None, 30), (29, 0, 30, 29), (45, 30, 45, 14),
])
def test_incomplete_or_inconsistent_page(total, seen, prior, actual):
    with pytest.raises(DataQualityError):
        size(dict(totalAnnouncement=total, announcements=[{}]*actual), seen, prior)


def test_receipt_reuse_and_tamper(tmp_path, monkeypatch):
    calls = []
    root = tmp_path / ROOT / "issuer-search"
    root.mkdir(parents=True)
    monkeypatch.setattr("scripts.cn_prior_directory.time.sleep", lambda _: None)
    monkeypatch.setattr("shutil.disk_usage", lambda _: type("Disk", (), {"free": 32*2**30})())

    def reply(request):
        assert request.method == "POST" and str(request.url) == API
        calls.append(request.url)
        return httpx.Response(200, json=dict(totalAnnouncement=0, announcements=[]))

    with httpx.Client(transport=httpx.MockTransport(reply)) as client:
        first = read(tmp_path, 1, client=client)
        assert read(tmp_path, 1, client=client) == first == read(tmp_path, 1)
        assert len(calls) == 1
        path, = (root / "directory").glob("*.json.gz")
        path.write_bytes(b"broken")
        with pytest.raises(DataQualityError):
            read(tmp_path, 1, client=client)
        assert len(calls) == 1


def test_budget_refusal_and_partial_page_are_terminal(tmp_path):
    args = params(LISTING, *windows()[0], 1)
    with pytest.raises(DataQualityError):
        check(tmp_path, args, object(), MAXIMUM)
    stop = tmp_path / "refused.json"
    stop.write_bytes(b"{}")
    with pytest.raises(DataQualityError):
        check(tmp_path, args, object(), 0)
    (tmp_path / "attempts").mkdir()
    stop.rename(tmp_path / "attempts" / (pin(args)+".json"))
    with pytest.raises(DataQualityError):
        check(tmp_path, args, object(), 0)
