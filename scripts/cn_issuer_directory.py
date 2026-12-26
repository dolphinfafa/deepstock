"""Read complete, dated CNINFO responses offline, including empty searches and non-PDF records."""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
import gzip
import json
import re

from deepstock.data.store import digest
from scripts.report_cn_correction_evidence import pin
from scripts.report_cn_interim_comparisons import API, check_entry
from scripts.report_cn_statement_evidence import require


def catalog(root):
    groups = {}
    for meta in sorted((root / "directory").glob("*.json")):
        obj = json.loads(meta.read_bytes())
        args = obj["params"]
        path = meta.with_name(meta.name + ".gz")
        require(obj["url"] == API and obj["http"] == 200 and pin(args) == meta.stem
                and obj["sha256"] == digest(path), "Unverified issuer request")
        subject, _, organization = args["stock"].partition(",")
        require((not subject and not organization) or (re.fullmatch("[0-9]{6}", subject) and organization),
                "Missing issuer or organization")
        batch = groups.setdefault((subject, args["seDate"], args["category"]), {})
        page = int(args["pageNum"])
        require(page not in batch, "Duplicate directory query")
        batch[page] = (args, organization, path, obj["sha256"])
    return groups


def metadata(entry):
    """Only the known indicator scripts are metadata. Never download or execute these URLs."""
    code, path, title, ms = entry
    match = re.fullmatch(r"finalpage/(20(?:1\d|20)-\d\d-\d\d)/cninfo\d+\.js", path)
    if not match:
        return False
    day = datetime.fromtimestamp(ms / 1000, timezone(timedelta(hours=8))).date()
    require(code and title.endswith("\u4e3b\u8981\u8d22\u52a1\u6307\u6807") and day.isoformat() == match[1],
            "Unknown non-report entry")
    return True


def inspect(group, code, first, last, category):
    """Return the raw issuer metadata, including size, organization, and page hashes."""
    require("20100101" <= first <= last <= "20201231" and (code or first == last), "Wrong directory range")
    period = date.fromisoformat(first).isoformat() + "~" + date.fromisoformat(last).isoformat()
    batch = group.get((code, period, category), {})
    rows, hashes = [], {}
    total, organization = None, None
    for page, (args, org, path, sha) in sorted(batch.items()):
        if organization is None:
            organization = org
        expected = dict(category=category, column="szse", isHLtitle="false", pageNum=str(page), pageSize="30",
                        plate="", seDate=period, searchkey="", secid="", sortName="", sortType="",
                        stock=code + "," + org if code else "", tabName="fulltext", trade="")
        require(len(hashes) + 1 == page and args == expected and org == organization and
                digest(path) == sha, "Changed request, organization, or response")
        data = json.loads(gzip.decompress(path.read_bytes()))
        expected_rows = data["totalAnnouncement"]
        if total is None:
            total = expected_rows
        require(type(total) is int and expected_rows == total and total >= 0, "Inconsistent response size")
        hashes[pin(args)] = sha
        for r in data.get("announcements") or []:
            line = [r["secCode"], r["adjunctUrl"], r["announcementTitle"], r["announcementTime"]]
            identifier = r["orgId"]
            require(identifier and (not code or (code == line[0] and str(identifier) == org)),
                    "Wrong issuer in directory")
            day = line[1][10:20].replace("-", "") if metadata(line) else check_entry(line, line[0])
            require(first <= day <= last, "Unrequested disclosure date")
            rows.append([*line, int(r.get("adjunctSize") or 0), identifier])
    require(hashes and len(rows) == len({(r[0], r[1]) for r in rows}) == total, "Incomplete issuer directory")
    return rows, hashes
