"""Recheck full original 8-K references and inventory 8-K/A metadata inside the H2 development horizon."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import date, datetime, timedelta
import gzip
import json
import re
from urllib.parse import urldefrag, urljoin

from scripts.capture_us_h2_exhibits import ARCHIVE_CHECKS, digest, document_url, history, sessions
from scripts.report_us_h2_exhibit_inventory import parse as page
from scripts.us_h2_later_evidence import (
    ACCESSION, AREA, BASE, DAYS, DataStore, END, GUARDS, MENTIONS, PROOF as PRIOR, ROLES, ROOT, SOURCE, edges,
    later, load, parse, parse_items, persist, pin, read_filing, relation, require, rules, submission,
)


PRIOR_WORDS = re.compile(r"\b(?:previously|original(?:ly)?|earlier|prior|amend(?:s|ing|ment|ed)?)\b", re.I)
REPORT = re.compile(r"\b(?:form\s+)?8[- ]?K\b|\bcurrent\s+report\b", re.I)
PROOF = "d9bccb71cbfa1e7247be709147534a165f8c51075cb0e8cbaaf48281339c075a"


def accepted(raw, day, mode):
    stamp = history.bulk_acceptance_to_utc(raw, mode)
    require("2023-12-01" <= stamp.astimezone(sessions.NEW_YORK).date().isoformat() <= day <= END.isoformat(),
            "Acceptance outside development")
    return stamp


def metadata(row, first, original, basis, mode):
    issuer, acc, start = original
    day, key = row["filing_date"], row["accession"]
    require(ACCESSION.fullmatch(key) and key != acc and int(row["cik"]) == int(issuer)
            and row["form"] in {"8-K", "8-K/A"} and "5.02" in parse_items(row["items_raw"])[0]
            and first.isoformat() <= day <= min(END, first+timedelta(days=DAYS)).isoformat()
            and start == first.isoformat() and basis[1] == start, "Unexpected linked filing")
    posted = accepted(row["acceptance_bulk"], day, mode)
    clock = accepted(basis[2], start, mode)
    request = dict(accession=key, cik=int(issuer), form=row["form"], filed=day, reported=row["report_date"],
                   accepted=posted.isoformat(), primary=row["primary_document"],
                   url=document_url(int(issuer), key, row["primary_document"]))
    require(date.fromisoformat(request["reported"]) <= date.fromisoformat(day), "Unexpected report date")
    return request, dict(source=pin(row), request=pin(request), same_day=start == day, order=relation(posted, clock),
                         amendment=row["form"] == "8-K/A", same_report=basis[3] == request["reported"])


def words(body, acc, filed, report):
    dates = {filed, report}
    references = []
    for i, j in edges(body):
        clause = body[i:j]
        mentions = {parse(m)[1] for m in MENTIONS.finditer(clause)} & dates
        if mentions:
            references.append(dict(filed=filed in mentions, report=report in mentions,
                                   filing=bool(REPORT.search(clause)), earlier=bool(PRIOR_WORDS.search(clause)),
                                   roles=[r for r in ROLES if rules.ROLE[r].search(clause)]))
    return dict(prior=bool(PRIOR_WORDS.search(body)), accession=bool(acc in body or acc.replace("-", "") in body),
                references=references, roles=[r for r in ROLES if rules.ROLE[r].search(body)])


def references(html, text, section, current, original, basis):
    issuer, acc, filed = original
    before = document_url(int(issuer), acc, basis[0])
    root = before.rsplit("/", 1)[0]+"/"
    links = [urldefrag(urljoin(current, str(v).strip()))[0] for v in page(html).xpath("//a[@href]/@href")]
    args = acc, date.fromisoformat(filed), date.fromisoformat(basis[3])
    return dict(primary=before in links, folder=any(v.startswith(root) for v in links),
                accession_in_html=acc in html or acc.replace("-", "") in html,
                full=words(text, *args), section=words(section, *args))


def raw_filing(item, store):
    key = item["accession"]
    result = read_filing(SOURCE, store, item)
    require(result, "Missing retained original")
    section, stamp, shared = result
    path = SOURCE / "documents" / key[:10] / (key+".json.gz")
    data = json.loads(gzip.decompress(path.read_bytes()))
    raw = json.loads(store.verified_path(store.get(data["capture_version"]), "raw").read_bytes())
    return raw["body"], data["text"], section, stamp, shared


def other_forms(archive, origin, start, stop):
    return [r for r in archive["rows"] if r["form"] in ("8-K", "8-K/A") and r["accession"] != origin
            and start <= r["filing_date"] <= stop and "5.02" not in parse_items(r["items_raw"])[0]]


def inspect(*, progress=False):
    config = SOURCE / "calibration.json"
    require(digest(config) == ARCHIVE_CHECKS[config.name], "Different registered source clock")
    mode = json.loads(config.read_bytes())["mode"]
    data = load(BASE / AREA / "later-evidence", PRIOR)
    store = DataStore(ROOT)
    rows, queue, cached = [], {}, {}
    require(data["end"] == END.isoformat() and data["followup_days"] == DAYS, "Wrong development bounds")
    for i, r in enumerate(data["records"], 1):
        original = r["filing"]
        c, acc, day = original
        issuer, first = int(c), date.fromisoformat(day)
        archive = json.loads((SOURCE / "submissions" / f"{issuer}.json").read_bytes())
        basis = submission(SOURCE, issuer, acc)
        days, records = later(archive, issuer, acc, first)
        extra = other_forms(archive, acc, day, (first+timedelta(days=days)).isoformat())
        require(days == r["days"] and all(int(t["cik"]) == issuer and ACCESSION.fullmatch(t["accession"])
                for t in extra), "Changed windows or unexpected CIK")
        record = dict(filing=pin(original), other=[dict(source=pin(x), amendment=x["form"] == "8-K/A",
                      same_day=x["filing_date"] == day, same_report=x["report_date"] == basis[3]) for x in extra],
                      related=[])
        for (age, entry), prior in zip(records, r["later"], strict=True):
            request, detail = metadata(entry, first, original, basis, mode)
            key = request["accession"]
            require(age == prior["days"] and detail["source"] == prior["source"]
                    and detail["amendment"] == prior["amendment"], "Different originally retained link")
            if detail["amendment"]:
                path = SOURCE / "documents" / key[:10] / (key+".json.gz")
                detail["retained"] = path.is_file()
                require(queue.setdefault(key, request) == request, "Conflicting amendment paths")
            else:
                if key not in cached:
                    cached[key] = raw_filing(entry, store)
                html, text, section, stamp, shared = cached[key]
                require(not shared and (not age or stamp == prior["source_document"]), "Different original response")
                support = references(html, text, section, request["url"], original, basis)
                require(not age or support["section"]["accession"] == prior["explicit_reference"], "Reference changed")
                detail.update(verified=stamp, section=bool(section), evidence=support)
            record["related"].append(detail)
        rows.append(record)
        if progress and i % 40 == 0:
            print("references", i, flush=True)
    require(len(rows) == 117 and len(queue) == 7, "Different amendment population")
    return dict(host="quantitative", inputs=[PRIOR, digest(config)], originals=len(cached),
                records=rows, requests=[queue[k] for k in sorted(queue)], **GUARDS)


def stats(rows):
    counts = Counter(rows=len(rows))
    for row in rows:
        counts["same_report"] += row["same_report"]
        if "order" in row:
            counts[row["order"]] += 1
        if "evidence" not in row:
            counts["retained"] += row.get("retained", False)
            continue
        data = row["evidence"]
        counts["has_section"] += row["section"]
        for label in ("primary", "folder", "accession_in_html"):
            counts[label] += data[label]
        for label in ("full", "section"):
            f = data[label]
            prefix = label+"_"
            counts[prefix+"accession"] += f["accession"]
            counts[prefix+"prior"] += f["prior"]
            for day in ("filed", "report"):
                clauses = [r for r in f["references"] if r[day]]
                counts[prefix+day] += bool(clauses)
                for key in ("filing", "earlier", "roles"):
                    counts[prefix+day+"_"+key] += any(r[key] for r in clauses)
    return counts


def counts(data):
    out = {}
    for kind in ("other", "related"):
        records = [x for r in data["records"] for x in r[kind]]
        for form in (False, True):
            for same in (False, True):
                name = ("amend" if form else "original")+("_same" if same else "_later")
                out[kind+"_"+name] = stats([r for r in records if r["amendment"] == form and r["same_day"] == same])
    return out


def report(*, save=False):
    data = inspect()
    require(pin(data) == PROOF, "Changed development lineages")
    if save:
        persist(BASE / AREA / "references", data)
    return dict(proof=PROOF, originals=data["originals"], counts=counts(data), **GUARDS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
