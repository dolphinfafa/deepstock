"""Independent evidence on each full report. No provider values are supplied to the reading functions."""
from __future__ import annotations

from collections import defaultdict
from datetime import datetime

from scripts.capture_cn_advanced_documents import DOCUMENTS, FOLDER, verify_claims
from scripts.cn_prior_sample import open_register
from scripts.cn_prior_text import VERSIONS
from scripts.cn_release_stream import DIGEST, day, roles
from scripts.report_cn_advanced_periods import relative
from scripts.report_cn_advanced_readings import expanded, notice
from scripts.report_cn_correction_evidence import pin
from scripts.report_cn_statement_evidence import require

INTERIM = {"statement_pair", "summary_pair", "explicit_before_first", "explicit_after_first", "cumulative_only"}
ANNUAL = {"summary", "statement"}


def positions(record):
    """Return one field per common physical reading. Include contradictory nonshared readings in the veto."""
    annual = record["period"][4:] == "1231"
    tags = ANNUAL if annual else INTERIM
    readings = []
    for engine in ("pdfium", "pypdf"):
        group = set()
        for number, line, label, *terms in record[engine]["cells"]:
            require(type(number) is int and number > 0 and type(line) is int and line > 0
                    and (number <= record["pages"] or not record["complete"])
                    and label in tags and len(terms) == (1 if annual else 3)
                    and terms[0] and all(v is None or DIGEST.fullmatch(v) for v in terms),
                    "Changed reported column, unit or physical location")
            group.add((number, label, *terms))
        readings.append(group)
    left, right = readings
    shared = left & right if record["complete"] else set()
    require(shared == {tuple(x) for x in record["common"]} and len(shared) == len(record["common"])
            and all(s[0] <= record["pages"] for s in shared), "Changed common cell locations")
    all_rows = left | right
    issues = [len({r[j] for r in all_rows if r[j]}) > 1 for j in range(2, 3 if annual else 5)]
    require(issues == record["conflict"], "Different conflict reading")
    notes = set()
    if not record["complete"]:
        notes.add("incomplete")
    if any(issues):
        notes.add("competing_values")
    if not shared:
        notes.add("no_shared_column")
    if annual and (record.get("competing") or (record.get("checked_sum") and not record.get("balanced"))):
        notes.add("quarter_warning")
    amounts = {r[2] for r in shared}
    return dict(pages=sorted({r[0] for r in shared}), layouts=sorted({r[1] for r in shared}),
                value=next(iter(amounts)) if len(amounts) == 1 else None, warnings=sorted(notes))


def combine(base, titles, proofs, *, supplemental=False):
    require(set(proofs) == set(DOCUMENTS), "Unknown or missing collecting host")
    records = {}
    for scope, (proof, ledger) in proofs.items():
        data = open_register(base / FOLDER / "readings", proof)
        expected = "server" if scope == "server" else "quantitative"
        require(data["source"] == DOCUMENTS[scope][-1] and data["host"] == expected
                and data["versions"] == VERSIONS and pin(data["ledger"]) == ledger
                and data["records"].keys() == data["ledger"].keys()
                and not records.keys() & data["records"].keys()
                and pin({p: r["proof"] for p, r in data["records"].items()}) == data["texts"],
                "Different receipt or extraction register")
        selected = expanded(data) if supplemental else data["records"]
        descriptions = {}
        for path, row in selected.items():
            code, period, stamp, status, kb = titles[path]
            version, received, size = data["ledger"][path]
            require(row["code"] == code and row["period"] == period and path[10:20].replace("-", "") == stamp
                    and day(period) < day(stamp) and row["source"] == version and size > 0
                    and datetime.fromisoformat(received).utcoffset() is not None
                    and (row["status"] == "notice") == (status == "note") == notice(path),
                    "Wrong historical identity or report")
            descriptions[path] = [period, code, kb]
        verify_claims(descriptions, scope)
        records.update(selected)
    require(records.keys() == titles.keys(), "Incomplete dated public inventory")
    return records


def documents(records, titles):
    """Support an indirect name only from an earlier direct source on the same verified organization."""
    direct = defaultdict(list)
    papers = {}
    for path, record in sorted(records.items()):
        code, period, stamp, label, _ = titles[path]
        require((code, period) == (record["code"], record["period"]) and period < stamp, "Wrong document")
        status, name = record["status"], record["name"]
        if status == "notice":
            require(label == "note", "Unregistered supplementary disclosure")
            continue
        require(status in {"direct", "name_only", "conflict", "uncertain_period", "uncertain_name", "unreadable"}
                and label in {"unmarked", "cancelled", "revised", "qualified"}, "Unknown issuer or version")
        if status in ("direct", "name_only"):
            require(name and DIGEST.fullmatch(name), "Missing verified legal name")
        field = positions(record)
        if record["complete"] and status == "direct" and label == "unmarked":
            direct[code, name].append((period, stamp, path))
        papers[path] = dict(code=code, period=period, stamp=stamp, label=label, status=status, anchors=[],
                            digest=record["source"], **field)
    for path, entry in papers.items():
        if entry["status"] == "name_only" and records[path]["complete"]:
            key = entry["code"], records[path]["name"]
            matches = [p for fiscal, stamp, p in direct[key] if fiscal < entry["period"] and stamp < entry["stamp"]]
            if matches:
                entry.update(status="earlier", anchors=sorted(matches))
    return papers


def assess(paths, papers, expected):
    """Retain the reading even where identity or revision evidence prevents corroboration."""
    if not paths:
        return dict(status="missing", paths=[])
    if len(paths) > 1:
        return dict(status="tie", paths=sorted(paths))
    paper = papers[paths[0]]
    warnings = paper["warnings"]
    differentiated = paper["value"] is not None and paper["value"] != expected
    if warnings:
        status = warnings[0]
    elif paper["status"] not in ("direct", "earlier"):
        status = "identity"
    elif differentiated:
        status = "different"
    else:
        require(paper["value"] and paper["pages"], "No comparable dated evidence")
        status = "same"
    return dict(status=status, paths=paths, title=paper["label"], publisher=paper["status"],
                warnings=warnings, different=differentiated, shared=bool(paper["pages"]),
                repeated=len(paper["pages"]) >= 2)


def dated_role(issuer, cut, role, detail, papers):
    period, stamp, expected, tag, paths = detail
    require(day(period) < day(stamp) < day(cut) <= "20201130" and DIGEST.fullmatch(expected)
            and len(paths) == len(set(paths)), "Unexpected period or cutoff evidence")
    by_date = defaultdict(list)
    for path in paths:
        row = papers[path]
        published = row["stamp"]
        require(row["code"] == issuer[:6] and row["period"] == period and period < published < cut
                and path[10:20].replace("-", "") == published, "Different dated source")
        by_date[published].append(path)
    ordered = sorted([d, path, papers[path]["label"]] for d in by_date for path in by_date[d])
    require(relative(ordered, stamp, cut)[0] == tag, "Inconsistent sequence of releases")
    first, last = min(by_date, default=None), max(by_date, default=None)
    groups = {}
    for label, key in (("exact", stamp), ("first", first), ("latest", last)):
        groups[label] = assess(sorted(by_date.get(key, ())), papers, expected)
    return dict(role=role, period=period, stamp=stamp, tag=tag, first_day=first, latest_day=last,
                visible=ordered, **groups)


def month(record, information, papers, notices):
    issuer, cut, group, version, degree, parts = record
    require((issuer, cut, group, version, degree) == tuple(information[k] for k in
            ("code", "cutoff", "history", "state", "group")), "Wrong historical observation")
    checked = {key: dated_role(issuer, cut, key, detail, papers) for key, detail in sorted(parts.items())}
    latest = checked["current"]["period"]
    periods = roles(latest)
    absent = group == "new_gap"
    require(not absent or "annual" in periods, "Unexpected gap at fiscal year-end")
    if absent:
        del periods["annual"]
    require({k: v["period"] for k, v in checked.items()} == periods
            and absent == (degree == "missing_annual"), "Missing or unexpected annual disclosure")
    tags = {r["tag"] for r in checked.values()}
    expected = ("missing_annual" if absent else "all_sole" if tags == {"sole"} else "no_exact"
                if tags & {"absent", "before", "after", "between"} else "versions")
    require(expected == degree, "Unverified month classification")
    alternatives = {k: not absent and all(r[k]["status"] == "same" for r in checked.values())
                    for k in ("exact", "first", "latest")}
    shared = alternatives["exact"]
    repeated = shared and all(r["exact"]["repeated"] for r in checked.values())
    note = any(any(date < cut for date in notices.get((issuer[:6], r["period"]), ())) for r in checked.values())
    clear = shared and degree == "all_sole" and not information["warning"] and not note
    return dict(issuer=issuer, cutoff=cut, history=group, degree=degree, version=version, roles=checked,
                warning=information["warning"], notice=note, paired_history=information["difference"],
                repeats=repeated, unmarked=clear, unmarked_repeated=bool(repeated and clear), **alternatives)


def caution_dates(titles):
    dates = defaultdict(list)
    for code, target, stamp, tag, _ in titles.values():
        if tag == "note":
            dates[code, target].append(stamp)
            if (code, target) == ("002575", "20190630"):
                dates[code, "20190930"].append(stamp)
    return dates


def earlier_evidence(repairs, titles, papers):
    """Independently verify prior two-page links. Never take a later comparison for the current period."""
    matching = defaultdict(set)
    for row in repairs["records"]:
        for fact in repairs["references"][row["evidence"]][1].values():
            for loc in fact["citations"]:
                path = loc["path"]
                if path not in papers:
                    continue
                code, period, stamp, *_ = titles[path]
                require(code == fact["code"][:6] and stamp == loc["issued"] and loc["digest"] == papers[path]["digest"],
                        "Changed prior file")
                if period != fact["period"] or stamp != fact["published"] or len(set(loc["pages"])) < 2:
                    continue
                matching[path].add((fact["token"], tuple(loc["pages"])))
    return matching


def intersection(evidence, cases, papers):
    counts, roles = defaultdict(int), defaultdict(int)
    terms, paths, observations = set(), set(), set()
    for c, cutoff, _, _, _, parts in cases:
        for role, (p, stamp, token, _, documents) in parts.items():
            for path in documents:
                if path not in evidence or papers[path]["stamp"] != stamp:
                    continue
                references = evidence[path]
                require({r[0] for r in references} == {token}, "Conflicting earlier signed terms")
                roles[role] += 1
                result = assess([path], papers, token)
                counts[result["status"]] += 1
                if result["status"] == "same":
                    overlap = max(len(set(pages) & set(papers[path]["pages"])) for _, pages in references)
                    counts["same_page_" + str(min(2, overlap))] += 1
                paths.add(path)
                terms.add((c, p, stamp, token))
                observations.add((c, cutoff))
    require(len(paths) == len(terms) == 212 and len(observations) == 393 and sum(roles.values()) == 409,
            "Changed earlier references")
    return dict(roles=dict(roles), readings=dict(counts), paths=len(paths), terms=len(terms), months=len(observations))
