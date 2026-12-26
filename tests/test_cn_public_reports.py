"""Only local, synthetic public receipts and exact in-scope paths are accepted."""
import pytest

from deepstock.data.store import DataQualityError
from scripts import cn_public_reports as public


def test_fixed_public_path_and_replay(tmp_path, monkeypatch):
    monkeypatch.setattr(public.time, "sleep", lambda _: None)
    monkeypatch.setattr(public.shutil, "disk_usage", lambda p: type("Disk", (), {"free": 14 * 2**30})())
    name = "finalpage/2018-04-30/123.PDF"

    class Client:
        def get(self, url, **opts):
            assert opts["follow_redirects"] is False
            return type("Result", (), dict(url=url, status_code=200, content=b"%PDF-test\n%%EOF"))()

    path, digest = public.retrieve(Client(), name, tmp_path)
    assert public.resolve(name, [tmp_path]) == (path, digest)
    assert public.resolve("finalpage/2018-04-29/123.PDF", [tmp_path]) is None
    with pytest.raises(DataQualityError):
        public.retrieve(Client(), name, tmp_path)
    path.write_bytes(b"%PDF-new\n%%EOF")
    with pytest.raises(DataQualityError):
        public.resolve(name, [tmp_path])


def test_wrong_dates_redirects_and_incomplete_body_fail(tmp_path):
    for value in ("finalpage/2021-01-01/123.PDF", "../a.pdf", "https://example.org/123.PDF"):
        with pytest.raises(DataQualityError):
            public.resolve(value, [tmp_path])
    for status, raw in [(301, b"%PDF-a\n%%EOF"), (200, b"No PDF"), (200, b"%PDF-a")]:
        with pytest.raises(DataQualityError):
            public.parse_response(status, raw)


def test_offline_inventory_has_no_fallback(tmp_path):
    path = "finalpage/2019-01-01/234.PDF"
    with pytest.raises(DataQualityError):
        public.collect([path], tmp_path, [], "absent")
    with pytest.raises(DataQualityError):
        public.collect([path, path], tmp_path, [], "duplicate")
    assert not list(tmp_path.iterdir())
