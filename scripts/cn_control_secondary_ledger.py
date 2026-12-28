"""Public capital structure history. CLI reopens one original HTML receipt offline."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
from hashlib import sha256
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import shutil

import httpx

from scripts.cn_control_fixed_balances import CODE, DEFAULT, SAFETY, intervals, persist, pin, require
from scripts.cn_paired_share_files import RESERVE, _command_lock


ROOT = "cn-control-register-20261228"
URL = "https://money.finance.sina.com.cn/corp/go.php/vCI_StockStructure/stockid/002564.phtml"
OTHER = "https://basic.10jqka.com.cn/002564/equity.html"
DIRECTORIES = {URL: ROOT, OTHER: "cn-control-structure-20261228"}
LIMIT = 2 * 1024**2
LOW, HIGH = "20131231", "20141231"
PROOF = "51f00fa9cfdf363ed65f9ce82d43ac3bdc3f430df27f5c05c757758e786dc354"


def now():
    return datetime.now(timezone.utc).isoformat()


def write(path, values):
    with path.open("x", encoding="ascii") as out:
        print(json.dumps(values, sort_keys=True), file=out)


def archive(base, *, authorization, url=URL):
    require(url in DIRECTORIES and authorization == (url, LOW, HIGH, LIMIT), "Different issuer or public endpoint")
    root = base / DIRECTORIES[url] / "source"
    with _command_lock(root, "source") as owned:
        require(owned and not (root / "attempt.json").exists() and not (root / "response.json").exists()
                and shutil.disk_usage(root).free >= RESERVE+LIMIT, "Previous request or insufficient storage")
        write(root / "attempt.json", dict(url=url, started=now()))
        with httpx.Client(trust_env=False, follow_redirects=False, timeout=25) as client:
            with client.stream("GET", url, headers={"Accept-Encoding": "identity"}) as response:
                mime = response.headers.get("Content-Type", "").split(";")[0].strip().lower()
                if response.status_code != 200:
                    write(root / "refused.json", dict(at=now(), status=response.status_code))
                require(response.status_code == 200 and mime == "text/html" and str(response.url) == url
                        and response.headers.get("Content-Encoding", "identity") == "identity",
                        "Unexpected public response")
                body = bytearray()
                for fragment in response.iter_raw(chunk_size=65536):
                    require(len(body) + len(fragment) <= LIMIT, "Page too large")
                    body.extend(fragment)
                require(0 < len(body) == int(response.headers.get("Content-Length", len(body))),
                        "Incomplete HTML")
        key = sha256(body).hexdigest()
        with (root / (key + ".html")).open("xb") as out:
            out.write(body)
        write(root / "response.json", dict(code=200, mime=mime, at=now(), size=len(body), digest=key))
    return reopen(base, url=url)


def reopen(base, *, url=URL):
    require(url in DIRECTORIES, "Unregistered public table")
    root = base / DIRECTORIES[url] / "source"
    start, end = (json.loads((root / (k+".json")).read_bytes()) for k in ("attempt", "response"))
    key = end["digest"]
    require(start["url"] == url and end["code"] == 200 and end["mime"] == "text/html"
            and re.fullmatch("[0-9a-f]{64}", key) and datetime.fromisoformat(start["started"]) <= datetime.fromisoformat(end["at"]),
            "Wrong public page or receipt")
    data = (root / (key+".html")).read_bytes()
    require(0 < len(data) == end["size"] <= LIMIT and sha256(data).hexdigest() == key, "Changed HTML")
    return data, dict(host="quantitative", request=pin(start), **end, **SAFETY)


class Rows(HTMLParser):
    def __init__(self):
        super().__init__()
        self.rows = []
        self.lines = []
        self.cell = None

    def handle_starttag(self, tag, attrs):
        if tag == "tr":
            self.lines = []
        elif tag in ("th", "td"):
            self.cell = []

    def handle_data(self, data):
        if self.cell is not None:
            self.cell.append(data)

    def handle_endtag(self, tag):
        if tag in ("th", "td") and self.cell is not None:
            self.lines.append("".join("".join(self.cell).split()))
            self.cell = None
        elif tag == "tr" and self.lines:
            self.rows.append(self.lines)
            self.lines = []


DATES = {
    LOW: ("20140419", "\u5b9a\u671f\u62a5\u544a"),
    "20140307": ("20140307", "\u80a1\u4efd\u6027\u8d28\u53d8\u52a8"),
    "20140311": ("20140307", "\u5176\u5b83\u4e0a\u5e02"),
    "20140515": ("20140515", "\u80a1\u4efd\u6027\u8d28\u53d8\u52a8"),
    "20140523": ("20140515", "\u9001\u3001\u8f6c\u80a1"),
    "20140912": ("20140910", "\u5176\u5b83\u4e0a\u5e02"),
    HIGH: ("20150422", "\u5b9a\u671f\u62a5\u544a"),
}
LABELS = ("\u00b7\u53d8\u52a8\u65e5\u671f", "\u00b7\u516c\u544a\u65e5\u671f", "\u00b7\u80a1\u672c\u7ed3\u6784\u56fe", "\u00b7\u53d8\u52a8\u539f\u56e0", "\u00b7\u603b\u80a1\u672c(\u5386\u53f2\u8bb0\u5f55)",
          "\u6d41\u901a\u80a1", "\u6d41\u901aA\u80a1(\u5386\u53f2\u8bb0\u5f55)", "\u9ad8\u7ba1\u80a1(\u5386\u53f2\u8bb0\u5f55)", "\u9650\u552eA\u80a1(\u5386\u53f2\u8bb0\u5f55)")
OFFSETS = tuple(range(-5, 6))


def units(cell, decimals):
    match = re.fullmatch(r"([0-9]+)\.([0-9]+)\u4e07\u80a1", cell)
    require(match and len(match[2]) == decimals and 1 <= decimals <= 4, "Wrong class precision")
    return int(match[1]+match[2]) * 10**(4-decimals)


def entries(rows):
    result = {}
    for n, first in enumerate(rows):
        if not first or first[0] != LABELS[0] or not any(LOW <= k <= HIGH for k in first[1:]):
            continue
        block = rows[n:n+9]
        require(tuple(row[0] for row in block) == LABELS and all(len(row) == 6 for row in block),
                "Changed capital table")
        for col, day in enumerate(first[1:], 1):
            if LOW <= day <= HIGH:
                item = [row[col] for row in block]
                require(day not in result and day in DATES and (item[1], item[3]) == DATES[day],
                        "Different change or announcement day")
                total = units(item[4], 1)
                opened, management, locked = (units(v, 3) for v in item[6:])
                gap = total-opened-management-locked
                require(abs(gap) <= 15 and min(opened, management, locked) > 0, "Unbalanced classes")
                result[day] = dict(published=item[1], classes=pin(item), balanced=gap == 0,
                                   opened={str(i): intervals(opened+i) for i in OFFSETS})
    require(result.keys() == DATES.keys() and list(result) == sorted(DATES, reverse=True), "Missing source record")
    return result


def inspect(base):
    raw, meta = reopen(base)
    page = raw.decode("gb18030")
    require("charset=gb2312" in page.lower() and "</html>" in page.lower()
            and re.search(r"(?is)<title>[^<]*002564[^<]*\u80a1\u672c\u7ed3\u6784[^<]*</title>", page), "Wrong stock or page")
    parser = Rows()
    parser.feed(page)
    parser.close()
    return dict(meta, rows=entries(parser.rows))


def report(base=DEFAULT.parent, *, save=False):
    data = inspect(base)
    require(pin(data) == PROOF, "Changed secondary history")
    if save:
        persist(base / ROOT / "register", data)
    return dict(proof=PROOF, size=data["size"], dates=len(data["rows"]),
                balanced=sum(row["balanced"] for row in data["rows"].values()), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
