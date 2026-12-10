"""Gated SEC EDGAR client and tolerant parsers for the US 8-K event logs.

The client refuses every request unless the operator has set a declared SEC
User-Agent and explicitly enabled live collection. Every response, including
HTTP errors and transport failures, is captured as provider evidence before any
parsing. ``observed_at`` is the timezone-aware UTC time the response body was
read, never the request start or an SEC-supplied time.

The URL formats and field names below are to be verified against the first
live capture (see .agent/workflows/us-sec-event-shadow.md). Parsers never guess:
an unrecognised shape is reported as unparsed.
"""
from __future__ import annotations

from base64 import b64encode
import gzip
import html
from io import BytesIO
import json
import os
import re
import threading
import time
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from typing import Callable
from urllib.parse import urljoin, urlsplit
from xml.etree import ElementTree
from zipfile import BadZipFile, ZipFile
from zlib import error as GzipDecodeError

import httpx

SEC_HOSTS = frozenset({"www.sec.gov", "data.sec.gov"})
CURRENT_FEED_URL = ("https://www.sec.gov/cgi-bin/browse-edgar?action=getcurrent&type=8-K&company=&dateb="
                    "&owner=include&start=0&count=100&output=atom")
HEADER_URL = "https://www.sec.gov/Archives/edgar/data/{cik}/{accession_plain}/{accession}-index-headers.html"
DAILY_INDEX_DIRECTORY = "https://www.sec.gov/Archives/edgar/daily-index/{year}/QTR{quarter}/"
ACCESSION = re.compile(r"(\d{10}-\d{2}-\d{6})")
MAX_REDIRECTS = 2
MAX_BODY_BYTES = 20 * 1024 * 1024
MAX_QUARTER_INDEX_BYTES = 64 * 1024 * 1024
QUARTER_MASTER_ENDPOINT = "quarterly-master-index"


class SecGateClosed(RuntimeError):
    """Live SEC requests are not enabled on this node."""


class SecRequestFailed(RuntimeError):
    def __init__(self, message: str, capture_version: str | None = None, observed_at: datetime | None = None):
        super().__init__(message)
        self.capture_version = capture_version
        self.observed_at = observed_at


class SecIndexUnavailable(SecRequestFailed):
    """The official directory does not list an index for the requested date."""


class UnsafeXml(ValueError):
    pass


class StructureError(ValueError):
    """Well-formed XML that is not the expected feed (for example a maintenance page)."""


ATOM_NS = "http://www.w3.org/2005/Atom"


def sec_gate(env=None) -> tuple[bool, str]:
    env = os.environ if env is None else env
    if str(env.get("DEEPSTOCK_SEC_OFFLINE", "")).strip().lower() == "true":
        return False, "DEEPSTOCK_SEC_OFFLINE is true"
    if not str(env.get("DEEPSTOCK_SEC_USER_AGENT", "")).strip():
        return False, "DEEPSTOCK_SEC_USER_AGENT is not set"
    if str(env.get("DEEPSTOCK_SEC_LIVE_ENABLED", "")).strip().lower() != "true":
        return False, "DEEPSTOCK_SEC_LIVE_ENABLED is not true"
    return True, "enabled"


class TokenBucket:
    """Thread-safe request pacer: at most ``rate`` requests per second.

    Each request is assigned a slot at least ``1 / rate`` seconds after the
    previous slot (no burst). The caller sleeps once until its slot, so the
    loop cannot spin on floating-point residue; slot spacing alone guarantees
    the rate even if a sleep returns slightly early.
    """

    def __init__(self, rate: float = 5.0, *, clock: Callable[[], float] = time.monotonic,
                 sleep: Callable[[float], None] = time.sleep):
        if rate <= 0 or rate > 5:
            raise ValueError("SEC request rate must be in (0, 5] per second")
        self.interval = 1.0 / float(rate)
        self.clock = clock
        self.sleep = sleep
        self.next_slot: float | None = None
        self.lock = threading.Lock()

    def acquire(self) -> float:
        """Wait for and return this request's slot time."""
        with self.lock:
            now = self.clock()
            slot = now if self.next_slot is None else max(now, self.next_slot)
            self.next_slot = slot + self.interval
            if slot > now:
                self.sleep(slot - now)
            return slot


@dataclass
class SecResponse:
    url: str
    http_status: int
    observed_at: datetime
    body: str
    capture_version: str
    redirects: list[str] = field(default_factory=list)


def _default_capture(provider, endpoint, value, market, restricted=False):
    from deepstock.data.capture import capture_response
    return capture_response(provider, endpoint, value, market, restricted=restricted)


def _require_sec_url(url: str) -> None:
    parts = urlsplit(url)
    if parts.scheme != "https" or parts.hostname not in SEC_HOSTS or parts.port not in (None, 443) \
            or parts.username or parts.password:
        raise SecRequestFailed(f"Refusing non-SEC URL: {parts.scheme}://{parts.hostname}")


class SecClient:
    def __init__(self, *, env=None, http: httpx.Client | None = None, capture=_default_capture,
                 limiter: TokenBucket | None = None, now: Callable[[], datetime] | None = None,
                 timeout: float = 20.0):
        self.env = os.environ if env is None else env
        self.capture = capture
        self.limiter = limiter or TokenBucket(5.0)
        self.now = now or (lambda: datetime.now(timezone.utc))
        self.http = http
        self.timeout = timeout
        self.requests = 0
        self._index_directories: dict[str, tuple[set[str], SecResponse]] = {}

    def enabled(self) -> tuple[bool, str]:
        return sec_gate(self.env)

    def _client(self) -> httpx.Client:
        if self.http is None:
            self.http = httpx.Client(timeout=httpx.Timeout(self.timeout, connect=5.0), follow_redirects=False)
        return self.http

    def get(self, endpoint: str, url: str) -> SecResponse:
        ok, reason = self.enabled()
        if not ok:
            raise SecGateClosed(reason)
        agent = str(self.env.get("DEEPSTOCK_SEC_USER_AGENT", "")).strip()
        redirects: list[str] = []
        current = url
        while True:
            _require_sec_url(current)
            self.limiter.acquire()
            self.requests += 1
            try:
                response = self._client().get(current, headers={"User-Agent": agent, "Accept-Encoding": "gzip, deflate"},
                                              follow_redirects=False)
                observed = self.now()
                status = response.status_code
                location = response.headers.get("location")
            except httpx.HTTPError as error:
                observed = self.now()
                version = self.capture("SEC", endpoint, {
                    "url": current, "http_status": None, "observed_at": observed.isoformat(),
                    "error": f"{type(error).__name__}: {error}"[:500], "body": None,
                }, "US", restricted=False)
                raise SecRequestFailed(f"{type(error).__name__} for {endpoint}", version, observed) from error
            quarter_zip = endpoint == QUARTER_MASTER_ENDPOINT
            daily_gzip = urlsplit(url).path.endswith(".idx.gz") and response.content.startswith(b"\x1f\x8b")
            if status == 200 and (quarter_zip or daily_gzip):
                compressed = response.content
                encoding = "zip" if quarter_zip else "gzip"
                payload = {"url": current, "http_status": status, "observed_at": observed.isoformat(), "body": None,
                           f"{encoding}_size": len(compressed),
                           f"{encoding}_b64": b64encode(compressed[:MAX_BODY_BYTES]).decode("ascii")}
                version = self.capture("SEC", endpoint, payload, "US", restricted=False)
                try:
                    if len(compressed) > MAX_BODY_BYTES:
                        raise ValueError("Compressed payload exceeds the size limit")
                    if quarter_zip:
                        with ZipFile(BytesIO(compressed)) as archive:
                            member, = archive.infolist()
                            if member.filename.lower() != "master.idx" or not 0 < member.file_size <= MAX_QUARTER_INDEX_BYTES:
                                raise ValueError("Unexpected quarterly master archive member")
                            decoded = archive.read(member)
                            if len(decoded) != member.file_size:
                                raise ValueError("Incomplete quarterly master archive member")
                    else:
                        with gzip.GzipFile(fileobj=BytesIO(compressed)) as stream:
                            decoded = stream.read(MAX_BODY_BYTES + 1)
                        if len(decoded) > MAX_BODY_BYTES:
                            raise ValueError("Decompressed payload exceeds the size limit")
                except (BadZipFile, EOFError, OSError, ValueError, RuntimeError, GzipDecodeError) as error:
                    label = "quarterly master archive" if quarter_zip else "compressed daily index"
                    raise SecRequestFailed(f"Invalid {label}", version, observed) from error
                body = decoded.decode("utf-8", errors="replace")
                return SecResponse(current, status, observed, body, version, redirects)
            body = response.text
            if len(body.encode("utf-8", "replace")) > MAX_BODY_BYTES:
                body = body[:MAX_BODY_BYTES]
            version = self.capture("SEC", endpoint, {
                "url": current, "http_status": status, "observed_at": observed.isoformat(), "body": body,
            }, "US", restricted=False)
            if status in (301, 302, 303, 307, 308) and location:
                target = urljoin(current, location)
                redirects.append(target)
                if len(redirects) > MAX_REDIRECTS:
                    raise SecRequestFailed("Too many SEC redirects", version, observed)
                try:
                    _require_sec_url(target)
                except SecRequestFailed as error:
                    raise SecRequestFailed(str(error), version, observed) from None
                current = target
                continue
            return SecResponse(current, status, observed, body, version, redirects)

    def current_feed(self) -> SecResponse:
        return self.get("current-8k-atom", CURRENT_FEED_URL)

    def filing_header(self, cik: int | str, accession: str) -> SecResponse:
        return self.get("filing-index-headers", header_url(cik, accession))

    def daily_form_index(self, day: date) -> SecResponse:
        return fetch_daily_index(self.get, day, self._index_directories)


def header_url(cik: int | str, accession: str) -> str:
    if not ACCESSION.fullmatch(accession):
        raise ValueError("Invalid accession number")
    return HEADER_URL.format(cik=int(str(cik)), accession_plain=accession.replace("-", ""), accession=accession)


def daily_index_directory_url(day: date) -> str:
    return DAILY_INDEX_DIRECTORY.format(year=day.year, quarter=(day.month - 1) // 3 + 1) + "index.json"


def daily_index_url(day: date, kind: str = "form", *, compressed: bool = False) -> str:
    if kind not in ("form", "company"):
        raise ValueError("Unknown daily index format")
    suffix = ".idx.gz" if compressed else ".idx"
    return urljoin(daily_index_directory_url(day), f"{kind}.{day:%Y%m%d}{suffix}")


def fetch_daily_index(get, day: date, directories: dict) -> SecResponse:
    """Select an official listed index before requesting a file."""
    directory_url = daily_index_directory_url(day)
    if directory_url not in directories:
        response = get("daily-index-directory", directory_url)
        if response.http_status != 200:
            raise SecRequestFailed(f"Daily index directory HTTP {response.http_status}",
                                   response.capture_version, response.observed_at)
        try:
            items = json.loads(response.body)["directory"]["item"]
            if not isinstance(items, list) or any(not isinstance(x.get("name"), str) for x in items):
                raise ValueError("Invalid directory listing")
            names = {x["name"] for x in items}
        except (ValueError, KeyError, TypeError, AttributeError) as error:
            raise SecRequestFailed("Invalid daily index directory", response.capture_version, response.observed_at) from error
        directories[directory_url] = names, response
    names, response = directories[directory_url]
    for kind in ("form", "company"):
        for compressed in (False, True):
            url = daily_index_url(day, kind, compressed=compressed)
            if url.rsplit("/", 1)[1] in names:
                return get(f"daily-{kind}-index", url)
    raise SecIndexUnavailable(f"No form or company index listed for {day}", response.capture_version, response.observed_at)


def safe_xml(text: str) -> ElementTree.Element:
    """Parse XML after rejecting any DTD or entity declaration."""
    lowered = str(text or "").lower()
    if "<!doctype" in lowered or "<!entity" in lowered:
        raise UnsafeXml("XML with a DOCTYPE or ENTITY declaration is rejected")
    return ElementTree.fromstring(text)


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _child_text(node, name: str) -> str | None:
    for child in node:
        if _local(child.tag) == name:
            return (child.text or "").strip()
    return None


def parse_current_feed(text: str) -> dict:
    """Parse the EDGAR current-filings Atom feed.

    Returns ``{"entries": [...], "unparsed": n}``. Each entry has accession,
    form, cik, company, updated and link. Raises UnsafeXml/ParseError for a
    document that is not safe, well-formed XML, and StructureError when the
    root is not an Atom ``feed`` with ``title`` and ``updated``. A valid feed
    with zero entries is a genuine empty result. An entry without id, title,
    link href, updated and category term, or without an accession and CIK, is
    counted as unparsed.
    """
    root = safe_xml(text)
    if root.tag != f"{{{ATOM_NS}}}feed":
        raise StructureError(f"Expected Atom feed root, found {root.tag[:80]}")
    if root.find(f"{{{ATOM_NS}}}title") is None or root.find(f"{{{ATOM_NS}}}updated") is None:
        raise StructureError("Atom feed lacks title or updated")
    entries, unparsed = [], 0
    for entry in root.findall(f"{{{ATOM_NS}}}entry"):
        ident = (entry.findtext(f"{{{ATOM_NS}}}id") or "").strip()
        title = (entry.findtext(f"{{{ATOM_NS}}}title") or "").strip()
        updated = (entry.findtext(f"{{{ATOM_NS}}}updated") or "").strip()
        link_node = entry.find(f"{{{ATOM_NS}}}link")
        category = entry.find(f"{{{ATOM_NS}}}category")
        link = link_node.attrib.get("href", "") if link_node is not None else ""
        form = (category.attrib.get("term") or "").strip() if category is not None else ""
        match = ACCESSION.search(ident) or ACCESSION.search(link)
        title_match = re.match(r"^\s*(\S+)\s+-\s+(.*?)\s+\((\d{1,10})\)", title)
        cik_match = re.search(r"/edgar/data/(\d{1,10})/", link)
        cik = title_match[3] if title_match else cik_match[1] if cik_match else None
        if not (ident and title and updated and link and form and match and cik):
            unparsed += 1
            continue
        entries.append({
            "accession": match[1],
            "form": form,
            "cik": int(cik),
            "company": title_match[2].strip() if title_match else None,
            "updated": updated,
            "link": link,
        })
    return {"entries": entries, "unparsed": unparsed}


_FIELD = re.compile(r"^[ \t]*([A-Z][A-Z0-9 \-]*?):[ \t]*(.*?)[ \t]*$", re.M)
_PARTY_SECTIONS = {"FILER": "filer", "SUBJECT COMPANY": "subject", "FILED BY": "filed_by"}


# Form 8-K item captions. SEC headers list items as ``ITEM INFORMATION``
# descriptions, not numbers. Matching uses normalized prefixes so minor
# punctuation differences do not matter; an unrecognised description is
# reported as unknown so the filing is routed to ``unparsed`` instead of
# guessing.
ITEM_TITLES = {
    "1.01": "Entry into a Material Definitive Agreement",
    "1.02": "Termination of a Material Definitive Agreement",
    "1.03": "Bankruptcy or Receivership",
    "1.04": "Mine Safety - Reporting of Shutdowns and Patterns of Violations",
    "1.05": "Material Cybersecurity Incidents",
    "2.01": "Completion of Acquisition or Disposition of Assets",
    "2.02": "Results of Operations and Financial Condition",
    "2.03": "Creation of a Direct Financial Obligation or an Obligation under an Off-Balance Sheet Arrangement",
    "2.04": "Triggering Events That Accelerate or Increase a Direct Financial Obligation",
    "2.05": "Costs Associated with Exit or Disposal Activities",
    "2.06": "Material Impairments",
    "3.01": "Notice of Delisting or Failure to Satisfy a Continued Listing Rule or Standard",
    "3.02": "Unregistered Sales of Equity Securities",
    "3.03": "Material Modification to Rights of Security Holders",
    "4.01": "Changes in Registrant's Certifying Accountant",
    "4.02": "Non-Reliance on Previously Issued Financial Statements",
    "5.01": "Changes in Control of Registrant",
    "5.02": "Departure of Directors or Certain Officers",
    "5.03": "Amendments to Articles of Incorporation or Bylaws",
    "5.04": "Temporary Suspension of Trading Under Registrant's Employee Benefit Plans",
    "5.05": "Amendments to the Registrant's Code of Ethics",
    "5.06": "Change in Shell Company Status",
    "5.07": "Submission of Matters to a Vote of Security Holders",
    "5.08": "Shareholder Director Nominations",
    "6.01": "ABS Informational and Computational Material",
    "6.02": "Change of Servicer or Trustee",
    "6.03": "Change in Credit Enhancement or Other External Support",
    "6.04": "Failure to Make a Required Distribution",
    "6.05": "Securities Act Updating Disclosure",
    "6.06": "Static Pool",
    "6.10": "Alternative Filings of Asset-Backed Issuers",
    "7.01": "Regulation FD Disclosure",
    "8.01": "Other Events",
    "9.01": "Financial Statements and Exhibits",
}

def _normalize(text: str) -> str:
    return re.sub(r"[^a-z0-9]", "", str(text or "").lower().replace("&", "and"))


_PREFIXES = sorted(((_normalize(title), item) for item, title in ITEM_TITLES.items()), key=lambda pair: -len(pair[0]))
_HEADER_TITLE_ALIASES = {
    _normalize("Cost Associated with Exit or Disposal Activities"): "2.05",
    _normalize("Material Modifications to Rights of Security Holders"): "3.03",
    _normalize("Shareholder Nominations Pursuant to Exchange Act Rule 14a-11"): "5.08",
}
_NUMBERED = re.compile(r"^\s*(?:item\s*)?(\d{1,2})\.(\d{2})\b", re.I)


def item_number(description: str) -> str | None:
    """Map one ITEM INFORMATION value to an item number, or None if unknown."""
    numbered = _NUMBERED.match(str(description or ""))
    if numbered:
        candidate = f"{int(numbered[1])}.{numbered[2]}"
        return candidate if candidate in ITEM_TITLES else None
    normalized = _normalize(description)
    if not normalized:
        return None
    if normalized in _HEADER_TITLE_ALIASES:
        return _HEADER_TITLE_ALIASES[normalized]
    for prefix, item in _PREFIXES:
        if normalized.startswith(prefix):
            return item
    return None



def parse_filing_header(text: str, accession: str | None = None) -> dict:
    """Parse the SEC-HEADER from an ``-index-headers.html`` page.

    Status is ``complete`` only when acceptance time, submission type, filed
    date and at least one filer are present, and for 8-K forms every item
    description is recognised. Anything else is ``unparsed`` with reasons.
    """
    plain = html.unescape(str(text or ""))
    reasons: list[str] = []
    acceptance = re.search(r"<ACCEPTANCE-DATETIME>\s*(\d{14})", plain)
    body = re.sub(r"<[^>]+>", "\n", plain)
    fields: dict[str, list[str]] = {}
    parties: list[dict] = []
    section = None
    pending: dict = {}
    for line in body.splitlines():
        stripped = line.strip()
        if stripped.rstrip(":") in _PARTY_SECTIONS and stripped.endswith(":"):
            if pending.get("cik"):
                parties.append(pending)
            section = _PARTY_SECTIONS[stripped.rstrip(":")]
            pending = {"role": section}
            continue
        match = _FIELD.match(line)
        if not match:
            continue
        key, value = match[1].strip(), match[2].strip()
        fields.setdefault(key, []).append(value)
        if section and key == "COMPANY CONFORMED NAME" and "name" not in pending:
            pending["name"] = value
        elif section and key == "CENTRAL INDEX KEY" and "cik" not in pending and value.isdigit():
            pending["cik"] = int(value)
    if pending.get("cik"):
        parties.append(pending)
    form = (fields.get("CONFORMED SUBMISSION TYPE") or [None])[0]
    filed = (fields.get("FILED AS OF DATE") or [None])[0]
    period = (fields.get("CONFORMED PERIOD OF REPORT") or [None])[0]
    found_accession = (fields.get("ACCESSION NUMBER") or [None])[0]
    descriptions = fields.get("ITEM INFORMATION", [])
    items, unknown = [], []
    for description in descriptions:
        number = item_number(description)
        if number is None:
            unknown.append(description)
        elif number not in items:
            items.append(number)
    if not acceptance:
        reasons.append("missing ACCEPTANCE-DATETIME")
    if not form:
        reasons.append("missing CONFORMED SUBMISSION TYPE")
    if not filed or not re.fullmatch(r"\d{8}", filed):
        reasons.append("missing FILED AS OF DATE")
    if not any(party["role"] == "filer" for party in parties):
        reasons.append("missing FILER CIK")
    if accession and found_accession and found_accession != accession:
        reasons.append("accession mismatch")
    if form and form.upper().startswith("8-K"):
        if not descriptions:
            reasons.append("8-K without ITEM INFORMATION")
        if unknown:
            reasons.append("unrecognised ITEM INFORMATION")
    return {
        "status": "unparsed" if reasons else "complete",
        "reasons": reasons,
        "acceptance_raw": acceptance[1] if acceptance else None,
        "form": form,
        "is_amendment": bool(form and form.upper().endswith("/A")),
        "filed_date": f"{filed[:4]}-{filed[4:6]}-{filed[6:]}" if filed and re.fullmatch(r"\d{8}", filed) else None,
        "period_of_report": f"{period[:4]}-{period[4:6]}-{period[6:]}" if period and re.fullmatch(r"\d{8}", period) else None,
        "items": items,
        "unknown_items": unknown,
        "parties": parties,
    }


_INDEX_ROW = re.compile(
    r"^(?P<form>\S+(?: \S+)*?)\s{2,}(?P<company>.+?)\s{2,}(?P<cik>\d{1,10})\s+(?P<date>\d{8})\s+"
    r"(?P<file>edgar/data/\S+?\.txt)\s*$")
_INDEX_HEADER = "Form Type Company Name CIK Date Filed File Name".split()
_COMPANY_INDEX_HEADER = "Company Name Form Type CIK Date Filed File Name".split()
_COMPANY_INDEX_ROW = re.compile(
    r"^(?P<company>.{62})(?P<form>.+?)\s{2,}(?P<cik>\d{1,10})\s+(?P<date>\d{8})\s+"
    r"(?P<file>edgar/data/\S+?\.txt)\s*$")


def parse_daily_form_index(text: str) -> dict:
    """Parse either official fixed-width form or company daily index.

    Returns rows (form, company, cik, date_filed, accession), the number of
    unparsed data lines, and whether the column header and dashed separator
    were found. EDGAR may wrap the header across two adjacent lines.
    """
    lines = str(text or "").splitlines()
    start = next((i for i, line in enumerate(lines) if line.strip() and set(line.strip()) == {"-"}), None)
    if start is None:
        return {"rows": [], "unparsed": 0, "separator_found": False, "header_found": False}
    headers = [" ".join(lines[max(0, start - width):start]).split() for width in (1, 2)]
    company_format = _COMPANY_INDEX_HEADER in headers
    header_found = company_format or _INDEX_HEADER in headers
    row_pattern = _COMPANY_INDEX_ROW if company_format else _INDEX_ROW
    rows, unparsed = [], 0
    for line in lines[start + 1:]:
        if not line.strip():
            continue
        match = row_pattern.match(line.rstrip())
        accession = ACCESSION.search(match["file"]) if match else None
        if not match or not accession:
            unparsed += 1
            continue
        stamp = match["date"]
        rows.append({
            "form": match["form"].strip(),
            "company": match["company"].strip(),
            "cik": int(match["cik"]),
            "date_filed": f"{stamp[:4]}-{stamp[4:6]}-{stamp[6:]}",
            "accession": accession[1],
        })
    return {"rows": rows, "unparsed": unparsed, "separator_found": True, "header_found": header_found}
