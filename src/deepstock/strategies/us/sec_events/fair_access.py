"""SEC fair-access guard for bulk historical downloads.

Wraps the gated, capturing ``SecClient`` used by the pilot without changing
it. SEC's fair-access policy asks automated clients to declare a contact
User-Agent (the existing gate), stay under 10 requests/second (history uses
2/second) and stop when SEC signals over-use:

* HTTP 403 from www.sec.gov or data.sec.gov is treated as an access block:
  the whole stage stops at once and a cool-down file blocks every further
  history request for ``FORBIDDEN_COOLDOWN`` (default 15 minutes). Nothing is
  retried inside the cool-down.
* HTTP 429 and 503 are throttling: retry after 60, 120, 240 and 480 seconds;
  if all retries fail, set a cool-down and stop the stage.
* Other 5xx responses retry with the same backoff, then fail that item only.

Every attempt is still captured by ``SecClient`` before any decision.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import time
from typing import Callable

from deepstock.data.sec_edgar import SecClient, SecRequestFailed, fetch_daily_index, header_url

FORBIDDEN_COOLDOWN = timedelta(minutes=15)
THROTTLE_COOLDOWN = timedelta(minutes=10)
BACKOFF_SECONDS = (60, 120, 240, 480)
THROTTLE_STATUSES = {429, 503}


class SecAccessStopped(RuntimeError):
    """SEC refused or throttled access; the stage must stop and the run is incomplete."""

    def __init__(self, reason: str, until: datetime):
        super().__init__(f"{reason}; SEC history requests paused until {until.isoformat()}")
        self.reason, self.until = reason, until


class FairAccessClient:
    def __init__(self, client: SecClient, cooldown_path: Path, *, sleep: Callable[[float], None] = time.sleep,
                 now: Callable[[], datetime] | None = None, backoff=BACKOFF_SECONDS):
        self.client = client
        self.cooldown_path = Path(cooldown_path)
        self.sleep = sleep
        self.now = now or (lambda: datetime.now(timezone.utc))
        self.backoff = tuple(backoff)
        self.stats = {"requests": 0, "throttled": 0, "server_errors": 0, "forbidden": 0}
        self._index_directories = {}

    def enabled(self):
        return self.client.enabled()

    def cooldown_until(self) -> datetime | None:
        if not self.cooldown_path.exists():
            return None
        until = datetime.fromisoformat(json.loads(self.cooldown_path.read_text(encoding="utf-8"))["until"])
        return until if until > self.now() else None

    def _stop(self, reason: str, pause: timedelta) -> None:
        until = self.now() + pause
        self.cooldown_path.parent.mkdir(parents=True, exist_ok=True)
        self.cooldown_path.write_text(json.dumps({"until": until.isoformat(), "reason": reason,
                                                  "set_at": self.now().isoformat()}), encoding="utf-8")
        raise SecAccessStopped(reason, until)

    def get(self, endpoint: str, url: str):
        until = self.cooldown_until()
        if until is not None:
            raise SecAccessStopped("cool-down active", until)
        attempt = 0
        while True:
            self.stats["requests"] += 1
            response = self.client.get(endpoint, url)
            status = response.http_status
            if status == 403:
                self.stats["forbidden"] += 1
                self._stop(f"HTTP 403 for {endpoint} ({response.capture_version})", FORBIDDEN_COOLDOWN)
            if status in THROTTLE_STATUSES or 500 <= status < 600:
                throttled = status in THROTTLE_STATUSES
                self.stats["throttled" if throttled else "server_errors"] += 1
                if attempt >= len(self.backoff):
                    if throttled:
                        self._stop(f"HTTP {status} persisted for {endpoint}", THROTTLE_COOLDOWN)
                    raise SecRequestFailed(f"HTTP {status} for {endpoint} after {attempt} retries",
                                           response.capture_version, response.observed_at)
                self.sleep(self.backoff[attempt])
                attempt += 1
                continue
            return response

    def daily_form_index(self, day):
        return fetch_daily_index(self.get, day, self._index_directories)

    def filing_header(self, cik, accession):
        return self.get("filing-index-headers", header_url(cik, accession))
