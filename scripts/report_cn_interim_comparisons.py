"""Compare filed YTD columns on their own dates with a private, fixed development register."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import date, datetime, timedelta, timezone
import gzip
import json
from pathlib import Path
import re
import subprocess
import unicodedata

from deepstock.data.store import digest
from deepstock.research.portfolio.adapters.cn import exchange_symbol
from scripts.audit_cn_statement_timeline import FOLLOW_UP, persist
from scripts.capture_cn_statement_versions import EXTRA
from scripts.report_cn_correction_evidence import amount, pin, values
from scripts.report_cn_historical_disclosures import ADDITIONS
from scripts.report_cn_statement_evidence import URL, require, verify_pdf
from scripts.report_cn_vintage_bridge import EVIDENCE

DIRECTORY = "62a9b1529c9ad6c235723484503155855fbfcd4748aaa8c8cd710156565d8011"
SPRING = "372fc359c710aef7a89dd0b5678899851e990f0d67d4fc31f6e03df6adae9c37"
CATEGORIES = {"0331": r"\u7b2c?[\u4e001]\u5b63(?:\u5ea6)?", "0630": r"(?:\u534a\u5e74(?:\u5ea6)?|\u4e2d\u671f)", "0930": r"\u7b2c?[\u4e093]\u5b63(?:\u5ea6)?", "1231": r"\u5e74?\u5ea6"}
SUBJECT = re.compile(r"\u5f52\u5c5e(?:\u4e8e)?(?:\u4e0a\u5e02\u516c\u53f8|\u6bcd\u516c\u53f8|\u516c\u53f8)(?:\u6240\u6709\u8005|\u666e\u901a\u80a1\u80a1\u4e1c|\u80a1\u4e1c)(?:\u7684)?\u51c0\u5229\u6da6")
NEGATIVE = re.compile(r"\u975e\u7ecf\u5e38|\u6263\u9664|\u6263\u975e|\u7efc\u5408\u6536\u76ca|\u5c11\u6570\u80a1\u4e1c|\u6bcf\u80a1\u6536\u76ca")
STATEMENT = re.compile(r"(\u5408\u5e76|\u6bcd\u516c\u53f8)(\u5e74\u521d(?:\u5230|\u81f3)\u62a5\u544a\u671f\u672b|\u672c\u62a5\u544a\u671f)?\u5229\u6da6\u8868")
SECURITY = re.compile(r"finalpage/(20(?:1\d|20)-\d\d-\d\d)/(\d+)\.[Pp][Dd][Ff]")


def norm(s):
    return "".join(unicodedata.normalize("NFKC", s).split())


def full_report(title, period):
    clean = norm(title)
    return bool(re.fullmatch(period[:4] + r"\u5e74?" + CATEGORIES[period[4:]] + r"\u62a5\u544a(?:\u5168\u6587)?(?:\([^()]+\))?", clean)
                and not re.search(r"\u6458\u8981|\u6b63\u6587|\u82f1\u6587|\u82f1\u8bed|\u9999\u6e2f|H\u80a1|\u82f1\u8bd1", clean))


def supplementary(title):
    return ("2019" in title and bool(re.search("\u5ef6\u671f\u62ab\u9732|\u5ef6\u8fdf\u62ab\u9732|\u4e3b\u8981\u7ecf\u8425\u4e1a\u7ee9", title))
            and not re.search("\u76d1\u4e8b|\u4e13\u9879|\u5ba1\u6838|\u95ee\u8be2|\u610f\u89c1|\u56de\u590d", title))


def check_entry(entry, code, expected=None):
    symbol, path, label, time_ms = entry
    hit = SECURITY.fullmatch(path)
    require(hit and symbol == code and label and isinstance(time_ms, int), "Wrong dated issuer record")
    stamp = date.fromisoformat(hit[1]).strftime("%Y%m%d")
    local = datetime.fromtimestamp(time_ms / 1000, timezone(timedelta(hours=8)))
    require(local.strftime("%Y%m%d") == stamp and (not expected or stamp == expected), "Different disclosure day")
    return stamp


def native(entry, roots):
    name = entry[1].split("/")[-1].lower()
    for base in roots:
        f = base / "pdf" / name
        if not f.is_file():
            continue
        meta = json.loads(f.with_suffix(".json").read_bytes())
        if meta["path"] == entry[1]:
            verify_pdf(dict(source=URL + entry[1], document_sha256=meta["sha256"]), base)
            return f, digest(f)
    raise FileNotFoundError("Public PDF is not in the verified archive")


def extract(path):
    cmd = ["pdftotext", "-layout", str(path), "-"]
    body = subprocess.run(cmd, capture_output=True, timeout=130, check=True).stdout.decode("utf-8")
    return body.split("\f")


def records(pages, keys):
    """Positions are one-based. The tuple is current, prior comparison, previous publication."""
    for n, pg in enumerate(pages, 1):
        for m, line in enumerate(pg.splitlines(), 1):
            if "." not in line:
                continue
            digits = list(values(line))
            matched = [keys.index(v) if v in keys else -1 for v in map(amount, digits)]
            if any(k >= 0 for k in matched):
                yield n, m, matched


def parent(lines, index):
    """Require a complete label attached to the amount line, even when typeset over several lines."""
    text = re.sub(r"[-+.,0-9%()]+|\u4e0d\u9002\u7528", "", norm(lines[index]))
    if SUBJECT.search(text) and not NEGATIVE.search(text):
        return "single"
    if not text and index and index + 1 < len(lines) and SUBJECT.fullmatch(norm(lines[index - 1])):
        if norm(lines[index + 1]) == "(\u5143)":
            return "split"
    if NEGATIVE.search(text):
        return ""
    left = right = ""
    for span in range(1, 6):
        previous = lines[index - span] if index >= span else ""
        following = lines[index + span] if index + span < len(lines) else ""
        # A second monetary line ends the search in that direction.
        if left is not None:
            left = None if list(values(previous)) else norm(previous) + left
        if right is not None:
            right = None if list(values(following)) else right + norm(following)
        for a, b in ((left, ""), ("", right), (left, right)):
            if a is None or b is None:
                continue
            candidate = a + text + b
            for match in SUBJECT.finditer(candidate):
                if match.start() <= len(a) and match.end() >= len(a) + len(text) and not NEGATIVE.search(candidate):
                    if text or (match.start() < len(a) and match.end() > len(a)):
                        return "split"
    return ""


def headers(pages, pg, line):
    parts = pages[max(0, pg - 3):pg - 1] + ["\n".join(pages[pg - 1].splitlines()[:line - 1])]
    lines = "\n".join(parts).splitlines()
    head = norm("".join(lines[-185:]))
    recent = norm("".join(lines[-42:]))
    title = head.rfind("\u5229\u6da6\u8868")
    statement = head[max(0, title - 13):] if title >= 0 else ""
    # A statement can have one title page, one body page and a continuation.
    return statement, recent


CNY = re.compile(r"\u5355\u4f4d:?\(?(?:\u4eba\u6c11\u5e01)?\)?\u5143|\((?:\u4eba\u6c11\u5e01)?\u5143\)")
RANGE = r"1[-\u81f3~\u2014]9\u6708"
FOUR = re.compile(r"\u5408\u5e76\u6570?\u6bcd\u516c\u53f8\u5408\u5e76\u6570?\u6bcd\u516c\u53f8")
SINCE = re.compile(r"\u5e74\u521d(?:\u5230|\u81f3)\u62a5\u544a\u671f(?:\u671f)?\u672b|\u4e0a\u5e74\u521d\u81f3\u4e0a\u5e74\u62a5\u544a\u671f\u672b|" + RANGE)


def attested_layout(statement, period):
    """Return the pair of consolidated YTD column indexes, counting from zero."""
    head = statement[:200]
    if "\u5229\u6da6\u8868" not in head or not CNY.search(head):
        return None
    q3 = period.endswith("0930")
    if q3 and not (SINCE.search(head) or ("\u4e0a\u5e74\u5e74\u521d\u81f3\u62a5\u544a" in head and "7-9\u6708" in head)):
        return None
    year = int(period[:4])
    dated = re.search(fr"{year}\u5e74{RANGE}{year - 1}\u5e74{RANGE}", head)
    both = ("\u672c\u671f" in head and ("\u4e0a\u671f" in head or "\u4e0a\u5e74\u540c\u671f" in head)) or dated
    if FOUR.search(head) and both:
        return (0, 2, 4)
    if dated and re.search("\u5408\u5e76\u6bcd\u516c\u53f8\u9879\u76ee", head) and len(re.findall(RANGE, head)) >= 4:
        return (0, 1, 4)
    title = head[:head.index("\u5229\u6da6\u8868") + 3]
    match = STATEMENT.search(title)
    if not match or match[1] != "\u5408\u5e76":
        return None
    if q3 and "\u672c\u671f\u91d1\u989d\u4e0a\u671f\u91d1\u989d\u672c\u671f7-9\u6708\u4e0a\u671f7-9\u6708" in head:
        return (0, 1, 4)
    if q3 and "7-9\u6708" in head and both and "\u5e74\u521d\u81f3\u62a5\u544a\u671f" in head:
        return (2, 3, 4)
    if both and (not q3 or "7-9\u6708" not in head):
        return (0, 1, 2)
    return None


def classify(pages, pg, line, columns, period, current):
    """Return the strongest statement attestation, without changing any financial input."""
    rows = pages[pg - 1].splitlines()
    if not parent(rows, line - 1):
        return ""
    statement, near = headers(pages, pg, line)
    q3 = period.endswith("0930")
    if not current and q3 and len(columns) == 2 and columns[1] == 2 and CNY.search(near):
        if re.search(period[:4] + "\u5e747-9\u6708" + period[:4] + "\u5e741-9\u6708", near):
            return "summary"
    summary = (("\u4e0a\u5e74\u540c\u671f" in near and "\u672c\u62a5\u544a\u671f" in near and not q3) or
               ("\u5e74\u521d\u81f3\u62a5\u544a\u671f\u672b" in near and "\u4e0a\u5e74\u521d\u81f3\u4e0a\u5e74\u62a5\u544a\u671f\u672b" in near))
    if summary and CNY.search(near + norm(rows[line - 1])):
        before, after = near.rfind("\u8c03\u6574\u524d"), near.rfind("\u8c03\u6574\u540e")
        if (current and min(before, after) >= 0 and len(columns) == 4 and columns[-1] == -1
                and "\u589e\u51cf" in near and "(%)" in near):
            columns = columns[:3]
        if current and min(before, after) >= 0 and len(columns) == 3:
            if columns == ([0, 2, 1] if before < after else [0, 1, 2]):
                return "explicit_adjustment"
            if columns == ([0, -1, 1] if before < after else [0, 1, -1]):
                return "different_before"
        if current and columns == [0, 1] or not current and columns[0] == 2:
            return "summary"
    layout = attested_layout(statement, period)
    if layout is not None:
        a, b, size = layout
        if len(columns) == size and (columns[a] == 0 and columns[b] == 1 if current else columns[a] == 2):
            return "consolidated"
    return "label_only"


LEVELS = ("unmatched", "token", "same_row", "label_only", "summary", "consolidated", "different_before", "explicit_adjustment")


def describe(pages, claim, current):
    keys = [claim[7], claim[5], claim[3]]
    require(len(set(keys)) == 3, "Indistinguishable current and prior hashes")
    period = claim[6 if current else 1]
    level = 0
    anchors = []
    for p, n, cols in records(pages, keys):
        if current and 1 not in cols or not current and 2 not in cols:
            continue
        level = max(level, 1)
        if current and 0 not in cols:
            continue
        tag = classify(pages, p, n, cols, period, current) or "same_row"
        anchors.append([p, n, cols, tag])
        level = max(level, LEVELS.index(tag))
    return dict(status=LEVELS[level], locations=anchors)

API = "https://www.cninfo.com.cn/new/hisAnnouncement/query"
PERIODS = {"0331": "category_yjdbg_szsh;", "0630": "category_bndbg_szsh;", "0930": "category_sjdbg_szsh;"}
ANNUALS = "category_ndbg_szsh;"


def pinned(filename, expected):
    data = json.loads(filename.read_bytes())
    require(pin(data) == expected, "Unexpected comparison register")
    return data


def directory(root):
    """Replay archived pages, preserving the organization and the complete original parameters."""
    groups = {}
    for f in sorted((root / "directory").glob("*.json")):
        obj = json.loads(f.read_bytes())
        if obj.get("url") != API:
            continue
        args = obj["params"]
        path = f.with_name(f.name + ".gz")
        require(obj["http"] == 200 and pin(args) == f.stem and obj["sha256"] == digest(path),
                "Directory request or response changed")
        code, org = args["stock"].split(",")
        group = (code, args["seDate"], args["category"])
        batch = groups.setdefault(group, {})
        key = int(args["pageNum"])
        require(key not in batch, "Ambiguous directory pages")
        batch[key] = (args, org, path, obj["sha256"])
    return groups


def readback(group, code, first, last, category):
    require("20100101" <= first <= last <= "20201231", "Invalid directory scope")
    rows, hashes = [], {}
    expected, organization = None, None
    lo, hi = date.fromisoformat(first).isoformat(), date.fromisoformat(last).isoformat()
    period = lo + "~" + hi
    files = group.get((code, period, category), {})
    for page, (args, org, path, sha) in sorted(files.items()):
        if organization is None:
            organization = org
        require(page == len(hashes) + 1 and organization == org and org and
                args == dict(category=category, column="szse", isHLtitle="false", pageNum=str(page), pageSize="30",
                             plate="", seDate=period, searchkey="", secid="", sortName="", sortType="",
                             stock=code + "," + org, tabName="fulltext", trade=""), "Wrong query parameters")
        body = json.loads(gzip.decompress(path.read_bytes()))
        hashes[pin(args)] = sha
        if expected is None:
            expected = body["totalAnnouncement"]
        require(expected == body["totalAnnouncement"], "Inconsistent page totals")
        for r in body.get("announcements") or []:
            item = [r["secCode"], r["adjunctUrl"], r["announcementTitle"], r["announcementTime"]]
            day = check_entry(item, code)
            require(str(r["orgId"]) == org and first <= day <= last, "Outside issuer query")
            rows.append(item)
    require(hashes and len(rows) == len({r[1] for r in rows}) == expected, "Incomplete announcement directory")
    return rows, hashes


def naming(entry):
    title = norm(entry[2])
    if "\u5df2\u53d6\u6d88" in title:
        return "cancelled"
    if "\u66f4\u65b0\u540e" in title or "\u4fee\u8ba2" in title or "\u66f4\u6b63" in title:
        return "revised"
    return "unmarked"


def later_annual(full, summaries, notices, cutoffs):
    """Use only the first full report as evidence for timing. Never promote previews."""
    require(full and summaries and notices and len(set(cutoffs)) == len(cutoffs), "Incomplete annual review")
    initial = min(full)
    require(initial == min(summaries) and min(notices) < initial, "Earlier summary or missing delay notice")
    return dict(initial=initial, same=sum(d == initial for d in cutoffs),
                later=sum(d < initial for d in cutoffs), earlier=sum(d > initial for d in cutoffs))


def annual_audit(claims, query, fetch):
    out = []
    for i, (ticker, period, cuts, *_) in enumerate(claims):
        require(period == "20191231", "Wrong year in late annual sample")
        code = ticker[:6]
        rows = query("index", "annual" + str(i), code, "20200101", "20201231", ANNUALS)
        spring = query("delay", code, code, "20200401", "20200630", "")
        groups = {"full": [], "summary": [], "notice": [], "preliminary": []}
        for e in rows:
            title = norm(e[2])
            if full_report(title, period):
                key = "full"
            elif "\u6458\u8981" in title and full_report(title.replace("\u6458\u8981", ""), period):
                key = "summary"
            else:
                continue
            day = check_entry(e, code)
            groups[key].append([day, naming(e), fetch(e)[1]])
        for e in spring:
            if supplementary(e[2]):
                key = "preliminary" if "\u4e3b\u8981\u7ecf\u8425\u4e1a\u7ee9" in e[2] else "notice"
                groups[key].append([check_entry(e, code), naming(e), fetch(e)[1]])
        times = [[r[0] for r in groups[k]] for k in ("full", "summary", "notice")]
        check = later_annual(*times, cuts.split(","))
        out.append(dict(issuer=ticker, timing=check, documents=groups))
    counts = {k: sum(r["timing"][k] for r in out) for k in ("same", "later", "earlier")}
    for key in ("full", "summary", "notice", "preliminary"):
        counts[key] = sum(len(r["documents"][key]) for r in out)
        counts[key + "_issuers"] = sum(bool(r["documents"][key]) for r in out)
    return out, counts


REGISTER = "134a5227c8bd7800deddd504b9aee7c650496adaa5fffed2c9c47234cedd4887"
# Visual attestations are bound to public PDF bytes and the pre-existing amount fingerprints.
VISUAL = {
    "c719ab62c47577e196fd68a92f1c315cf836b3d33638799d16898bf766cc5c37":
        ("000519.SZ", "20170930", [19, 20], [2656411907, 4865453469]),
    "65bcba73402a491c3fe8899aec991e25a948d0255d4433eaec343290be507472":
        ("002506.SZ", "20120331", [1], [3621117394]),
    "4aaa462cd3dd8667a04dc6fbabef3857f39e5972f657eb1081870e85900c527e":
        ("000597.SZ", "20110930", [8, 9], [-12996175181, 17641839554]),
}
TOTAL_ONLY = "8c3b2a25ef82f6cc9ecfc047079282f2cc7cb6ac5ee95e3515b1b5900b873bcb"


def match_pages(pages, sha, claim, current):
    check = describe(pages, claim, current)
    if sha in VISUAL:
        code, period, numbers, fen = VISUAL[sha]
        require((claim[0], claim[6 if current else 1]) == (code, period) and len(pages) >= max(numbers)
                and list(map(amount, fen)) == ([claim[7], claim[5]] if current else [claim[3]]),
                "Changed manual row or publication")
        check.update(status="visual", reviewed_pages=numbers)
    elif sha == TOTAL_ONLY:
        require(claim[0] == "600145.SH" and claim[6] == "20190331" and current, "Wrong period for conflicting rows")
        summary = pages[2].splitlines()
        statement = pages[11].splitlines()
        require(parent(summary, 45) and list(values(summary[45])) == [-7322250, 985634806]
                and "\u4e94\u3001\u51c0\u5229\u6da6" in norm(statement[31]) and list(values(statement[31])) == [1036302849]
                and "\u5f52\u5c5e\u4e8e\u6bcd\u516c\u53f8\u80a1\u4e1c\u7684\u51c0\u5229\u6da6" in norm(statement[40]) and not list(values(statement[40]))
                and claim[5] == amount(1036302849) and claim[7] == amount(-7322250),
                "Changed summary or total profit discrepancy")
        check.update(status="total_only", reviewed_pages=[3, 12])
    return check


def rounding(pages, claim):
    """A ten-thousand-yuan IPO table can confirm a rounding interval only."""
    lines = pages[388].splitlines()
    row = list(values(lines[25]))
    require(claim[0] == "002715.SZ" and claim[1] == "20130930" and claim[2] == "20140108"
            and "\u5355\u4f4d:\u4e07\u5143" in norm(lines[17]) and "2013\u5e741\u81f39\u6708" in norm(lines[18])
            and parent(lines, 25) and len(row) == 2 and norm(lines[25]).endswith("607.00925.20")
            and amount(row[0] * 10000) == claim[3],
            "Changed IPO table")
    require(amount(2430897239) == claim[5] and 0 < abs(2430897239 - row[0] * 10000) < 5000,
            "Outside IPO rounding interval")
    return dict(status="rounded_ipo", reviewed_pages=[389])


def original_months(target, claims):
    raw = gzip.decompress((target / "review" / (REGISTER + ".json.gz")).read_bytes())
    register = json.loads(raw)
    require(pin(register) == REGISTER and register["strategy_input_approved"] is False, "Unverified dated observations")
    periods = {}
    for row in register["records"]:
        entry = dict(zip(register["columns"], row, strict=True))
        if entry["clean"] and entry["added_only"] and entry["alerts"] > 0:
            periods.setdefault((entry["c"], entry["new_period"]), set()).add(entry["cut"])
    out = []
    for a in claims:
        dates = sorted(periods.pop((a[0], a[6])))
        require([len(dates), min(dates), max(dates)] == a[8:] and a[2] < a[4] < dates[0], "Mixed periods")
        out.append(dates)
    require(not periods and sum(map(len, out)) == 420, "Changed observation count")
    return out


SPAN = "51ea81594ad4617459834bd18fc3fc10babc4e3b2e6d4e02516385342b3563c1"
ATTESTED = {"summary", "consolidated", "explicit_adjustment", "visual", "different_before"}


def corrected(pages, claim):
    anchors = []
    for p, n, cols in records(pages, [None, None, claim[5]]):
        tag = classify(pages, p, n, cols, claim[1], False)
        if tag in ("summary", "consolidated"):
            anchors.append([p, n, cols, tag])
    return anchors


def active(copies, cutoff):
    """Use no same-day version. Retain every applicable version on the last visible day."""
    known = [r for r in copies if r["day"] < cutoff]
    if not known:
        return []
    latest = max(r["day"] for r in known)
    return [r for r in known if r["day"] == latest]


def outcome(prior, current, cutoff):
    one, two = active(prior, cutoff), active(current, cutoff)
    if not one or not two:
        return "unavailable"
    if any(r["status"] == "rounded_ipo" for r in one):
        return "rounded_ipo"
    if len(one) != 1 or len(two) != 1:
        return "competing"
    before, later = one[0], two[0]
    if "cancelled" in (before["title"], later["title"]):
        return "cancelled"
    if before.get("correction"):
        return "corrected_prior"
    if before["status"] not in ATTESTED or later["status"] not in ATTESTED:
        return "other_or_unverified"
    if later["status"] == "different_before":
        return "different_before"
    if later["status"] == "explicit_adjustment":
        return "explicit_adjustment"
    return "changed_column"


def compare(i, a, months, query, fetch, reader):
    before, later = [], []
    code = exchange_symbol(a[0], a[2])[:6]
    require(code == exchange_symbol(a[0], a[4])[:6] and a[6] == str(int(a[1][:4]) + 1) + a[1][4:],
            "Issuer or period transition")
    span = query("span", str(i), code, a[2], a[-1], PERIODS[a[1][4:]])
    for current, items, period, day in [(False, before, a[1], a[2]), (True, later, a[6], a[4])]:
        key = ("later" if current else "before") + str(i)
        rows = query("index", key, code, day, day, "")
        same = [e for e in rows if full_report(e[2], period)]
        group = [e for e in span if full_report(e[2], period)]
        require(all(e in group for e in same) and all(e in same for e in group if check_entry(e, code) == day),
                "Different date and interval results")
        if not same:
            require(not current and a[0] == "002715.SZ", "Missing original report")
            group += [e for e in rows if "\u62db\u80a1\u610f\u5411\u4e66" in e[2] and "\u6458\u8981" not in e[2]]
        for e in sorted(group, key=lambda r: r[1]):
            d = check_entry(e, code)
            require(day <= d <= months[-1], "Earlier or out-of-scope full report")
            f, sha = fetch(e)
            pages = reader(f)
            if "\u62db\u80a1\u610f\u5411\u4e66" in e[2]:
                checks = rounding(pages, a)
            else:
                checks = match_pages(pages, sha, a, current)
                if not current and d != day:
                    checks["correction"] = corrected(pages, a)
            items.append(dict(day=d, first_day=d == day, title=naming(e), path=e[1], sha=sha, **checks))
        require(items and items[0]["day"] == day, "Missing dated original or IPO")
    return dict(before=before, later=later, months={d: outcome(before, later, d) for d in months})


def summarize(checks):
    stats = {}
    for role in ("before", "later"):
        copies = [r for check in checks for r in check[role]]
        first = [r for r in copies if r["first_day"]]
        other = [r for r in copies if not r["first_day"]]
        stats[role] = dict(first_day=dict(Counter(r["status"] for r in first)),
                           titles=dict(Counter(r["title"] for r in first)),
                           extra=dict(Counter(r["status"] for r in other)),
                           revised_to_comparative=sum(bool(r.get("correction")) for r in other))
    named, strict, explicit, comparison = 0, 0, 0, 0
    for check in checks:
        prior, current = [[r for r in check[k] if r["first_day"]] for k in ("before", "later")]
        compared = all(r["status"] in ATTESTED for r in current)
        comparison += int(compared)
        exact = compared and all(r["status"] in ATTESTED for r in prior)
        strict += int(exact)
        named += int(exact and len(prior) == len(current) == 1 and
                     all(r["title"] == "unmarked" for r in prior + current))
        explicit += int(exact and all(r["status"] == "explicit_adjustment" for r in current))
    counts = Counter(v for c in checks for v in c["months"].values())
    return dict(**stats, first_day_all_current=comparison, first_day_both=strict,
                first_day_single_unmarked=named, both_with_explicit_adjustment=explicit,
                issuer_months=dict(counts))


def report(target=EXTRA, evidence=EVIDENCE, additions=ADDITIONS, save=False):
    requests = {}
    docs = {}
    source = directory(additions)
    originals = pinned(target / "review" / (FOLLOW_UP + ".json"), FOLLOW_UP)
    claims = originals["alerts"]
    periods = original_months(target, claims)
    years = [row for row in originals["remaining"] if row[1] == "20191231"]
    checked = {label: pinned(additions / "comparisons" / (label + "-" + key + ".json"), key)
               for label, key in (("index", DIRECTORY), ("delay", SPRING), ("span", SPAN))}
    totals = {k: sum(map(len, v.values())) for k, v in checked.items()}

    def query(label, key, *args):
        entries, receipts = readback(source, *args)
        require(checked[label].pop(key) == entries, "Directory does not agree with dated request")
        requests.update(receipts)
        return entries

    def fetch(entry):
        path, sha = native(entry, [evidence, additions])
        require(docs.setdefault(entry[1], sha) == sha, "Inconsistent PDF identity")
        return path, sha

    annuals, annual_summary = annual_audit(years, query, fetch)
    rows = [compare(i, a, dates, query, fetch, extract) for i, (a, dates) in enumerate(zip(claims, periods, strict=True))]
    require(not any(checked.values()) and len(rows) == 114 and len(annuals) == 9, "Incomplete comparison review")
    inputs = pin([docs, requests])
    require(inputs == "7d0ebab4488720fff1d7374f4456d1e2b42a6e162d4eb3135205596aa875e1f1",
            "Unreviewed document or directory version")
    packet = dict(documents=docs, receipt_map=requests, claims=FOLLOW_UP, original_months=REGISTER,
                  annual=annuals, comparisons=rows, strategy_input_approved=False, outcomes_examined=False)
    require(pin(packet) == "16702190bfba7ad9c1dca85ac16910a6f46001e43a3718d068d0f63d41c3ae0a",
            "Statement review or layout changed")
    if save:
        persist(additions / "comparisons" / "verified", packet)
    return dict(verified_pdfs=len(docs), verified_pages=len(requests), original_rows=totals,
                evidence_sha256=inputs, packet_sha256=pin(packet), annual=annual_summary,
                interim=summarize(rows), strategy_input_approved=False, outcomes_examined=False)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=EXTRA.parent)
    cli.add_argument("--save-register", action="store_true")
    args = cli.parse_args()
    print(json.dumps(report(*(args.base / root.name for root in (EXTRA, EVIDENCE, ADDITIONS)), args.save_register),
                     sort_keys=True))
