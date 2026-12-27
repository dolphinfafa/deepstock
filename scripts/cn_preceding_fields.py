"""Freeze earlier filing registers and reproduce both signed histories without borrowing disclosures."""
from __future__ import annotations

from collections import Counter
from datetime import datetime
import json

from scripts.capture_cn_advanced_documents import validate_manifest
from scripts.capture_cn_advanced_identity import COVERS
from scripts.capture_cn_preceding_documents import EARLIER, HELD, INVENTORY
from scripts.cn_advanced_fields import caution_dates, combine, dated_role, documents, month
from scripts.cn_preceding_reports import AREA, DATES, REGISTER
from scripts.cn_prior_sample import open_register
from scripts.cn_prior_text import VERSIONS
from scripts.cn_release_stream import DIGEST, day, roles
from scripts.report_cn_advanced_evidence import COMBINED, DOCS, FOLDER, PERIODIC, REFERENCE, load, pin, require
from scripts.report_cn_advanced_links import IDENTITY, apply
from scripts.report_cn_advanced_physical import CORRECTED, PHYSICAL, corroborate

READINGS = {
    "server": ["001f83d74d9abbc595788a3c347a3af1797bb5a89029f4c73d752dfbe143ac61", HELD["server"]],
    "previous": ["a2896a24b0d6b36bbea8d0bd914f5382d6b4e75061dad72e215ad2104e4214fb", HELD["previous"]],
    "additional": ["d0531c2fdfb0edf6d1eab2b1b453ebad3b71395159f37ee991d7b9492ae14c0e", "f4a35d3c62b44c6847b6dd7e68253b37ca12c85864139808e59eabdacb739c1f"],
}


def sources(base):
    """No amount comparison. A path belongs to exactly one archive or the fixed shared decisions."""
    batch = load(base / EARLIER / "dates", DATES)
    titles = batch["titles"]
    original = json.loads((base / DOCS / "sources.json").read_bytes())
    require(pin(original) == COMBINED, "Changed new-side report inventory")
    shared = {p: [v[1], v[0], v[4]] for p, v in titles.items() if p in original}
    validate_manifest(shared, INVENTORY["shared"])
    require(all(titles[p] == original[p] and original[p][3] != "note" for p in shared),
            "An original shared report changed")
    records = {}
    for scope, (key, proof) in READINGS.items():
        packet = open_register(base / EARLIER / "readings", key)
        ledger, content = packet["ledger"], packet["records"]
        require(packet["host"] == ("server" if scope == "server" else "quantitative")
                and packet["source"] == INVENTORY[scope][-1] and packet["versions"] == VERSIONS
                and not packet["secondary"] and ledger.keys() == content.keys() and pin(ledger) == proof
                and packet["texts"] == pin({p: v["proof"] for p, v in content.items()})
                and not (records.keys() | shared.keys()) & content.keys(), "Unexpected historical evidence")
        expected = {}
        for p, record in content.items():
            code, period, stamp, _, kb = titles[p]
            version, clock, size = ledger[p]
            require(DIGEST.fullmatch(version) and datetime.fromisoformat(clock).utcoffset() is not None
                    and size > 0 and version == record["source"] and record["status"] != "notice"
                    and [record["code"], record["period"]] == [code, period]
                    and day(period) < day(stamp) == p[10:20].replace("-", ""), "Earlier report binding changed")
            layout = record["physical"]
            require(record["complete"] == bool(layout) and (not layout or layout["proof"] == record["proof"]),
                    "A physical page is not linked to the original native reading")
            expected[p] = [period, code, kb]
        validate_manifest(expected, INVENTORY[scope])
        records.update(content)
    require(records.keys() | shared.keys() == titles.keys() and len(records) == 1258, "Incomplete earlier inventory")
    return batch, records, original


def controls(base, batch, readings, original):
    """Only unmarked earlier printed identities may act as a comparison to the direct-only baseline."""
    after = load(base / FOLDER / "physical", PHYSICAL)
    names = load(base / COVERS / "links", IDENTITY)["records"]
    frozen = apply(after["papers"], names, "strict")
    current = combine(base, original, CORRECTED)
    titles = batch["titles"]
    native = documents({**current, **readings}, {**original, **titles})
    control, expanded = {}, {}
    for p in sorted(titles):
        if p in frozen:
            control[p] = expanded[p] = frozen[p]
            continue
        raw = readings[p]
        paper = native[p]
        if raw["complete"]:
            paper = corroborate(paper, raw, raw["physical"])
        if paper["status"] == "earlier":
            require(all(native[t]["status"] == "direct" and native[t]["label"] == "unmarked"
                        and native[t]["period"] < paper["period"] and native[t]["stamp"] < paper["stamp"]
                        for t in paper["anchors"]), "Inferred issuer chain or later publication")
            control[p] = dict(paper, status="name_only", anchors=[])
        else:
            control[p] = paper
        expanded[p] = paper
    return after["records"]["strict"], frozen, {"direct": control, "earlier": expanded}


def earlier_month(record, reference, papers, notices):
    code, cut, kind, ref, degree, parts = record
    require((code, cut, kind, ref) == tuple(reference[k] for k in ("code", "cutoff", "history", "state")),
            "Different reference month")
    require(roles(parts["current"][0]) == {key: detail[0] for key, detail in parts.items()},
            "Missing or additional earlier term")
    checked = {}
    absent = 0
    for label, detail in sorted(parts.items()):
        p, stamp, token, status, paths = detail
        if status not in ("missing_value", "outside"):
            checked[label] = dated_role(code, cut, label, detail, papers)
            continue
        require(not paths and label != "current", "Unavailable input has a borrowed document")
        if status == "missing_value":
            require(stamp is None and token is None, "Computed unavailable component")
            absent += 1
        else:
            require(p == "20091231" and day(p) < day(stamp) < day(cut) and DIGEST.fullmatch(token),
                    "Unexpected out-of-range source")
        checked[label] = dict(role=label, period=p, stamp=stamp, tag=status, visible=[],
                              **{k: dict(status=status, paths=[]) for k in ("first", "latest", "exact")})
    require(absent == int(kind == "new_period_addition") == int(degree == "missing_value")
            and (reference["periods"][0], reference["dates"][0]) == tuple(parts["current"][:2]),
            "Different original availability or date")
    alternatives = {k: all(v[k]["status"] == "same" for v in checked.values()) for k in ("first", "latest", "exact")}
    note = any(any(d < cut for d in notices.get((code[:6], term["period"]), ())) for term in checked.values())
    clear = alternatives["exact"] and degree == "all_sole" and not reference["warning"] and not note
    repeated = alternatives["exact"] and all(v["exact"]["repeated"] for v in checked.values())
    return dict(issuer=code, cutoff=cut, history=kind, version=ref, degree=degree, roles=checked,
                warning=reference["warning"], notice=note, paired_history=reference["difference"],
                repeats=repeated, unmarked=clear, unmarked_repeated=bool(repeated and clear), **alternatives)


def overlap(left, right):
    """Separate a reused period from a reused release. The arithmetic sign may change with its role."""
    earlier, later = [{v[1]: v for v in part} for part in (left, right)]
    require(len(earlier) == len(left) and len(later) == len(right), "Repeated fiscal period")
    result = []
    for period in sorted(earlier.keys() & later.keys()):
        a, b = earlier[period], later[period]
        if a[2] is None or b[2] is None:
            state = "missing"
        elif a[2] == b[2]:
            require(a[3] == b[3], "Different sums at one disclosure")
            state = "same"
        else:
            require(a[2] < b[2], "Added history reversed a date")
            state = "later_equal" if a[3] == b[3] else "later_different"
        result.append(dict(period=period, first=a[0], second=b[0], state=state,
                           opposite_weight=(a[0] == "interim") != (b[0] == "interim")))
    return result


def link(record, newer, reference, version, old, fresh):
    code, cut, group, key = record[:4]
    issuer, descriptions, signed, warning = version
    require(record[:4] == newer[:4] == [code, cut, group, pin(version)] and issuer == code
            and key == reference["state"] and warning == reference["warning"]
            and old["paired_history"] == fresh["paired_history"] == reference["difference"],
            "Inconsistent issuer or chronology")
    terms = []
    for side, item, result in (("1", record, old), ("joined", newer, fresh)):
        current = descriptions[side]
        require(current[0][0] == "current" and
                {v[0]: v[1:4] for v in current if v[2] or side == "1"} == {k: v[:3] for k, v in item[-1].items()}
                and ((signed[side] is None) == any(v[2] is None for v in current))
                and (not result["exact"] or DIGEST.fullmatch(signed[side] or "")), "Different historical components")
        terms.append({tuple(v[1:4]) for v in current if v[2]})
    require([descriptions[k][0][1] for k in ("1", "joined")] == reference["periods"]
            and [descriptions[k][0][2] for k in ("1", "joined")] == reference["dates"]
            and reference["periods"][0] < reference["periods"][1], "Not an advance in fiscal period")
    common = sorted([list(t) for t in terms[0] & terms[1]])
    paths = [{p for term in entry["roles"].values() for p in term["exact"]["paths"]} for entry in (old, fresh)]
    return dict(issuer=code, cutoff=cut, version=key, history=group, difference=reference["difference"],
                terms=common, paths=sorted(paths[0] & paths[1]), signed=signed,
                common=overlap(descriptions["1"], descriptions["joined"]),
                periods=reference["periods"], dates=reference["dates"], quarters=reference["quarters"],
                **{k: [old[k], fresh[k]] for k in ("exact", "first", "latest", "unmarked", "unmarked_repeated")})


def replay(base, batch, prior, frozen, original, papers):
    after = load(base / FOLDER / "evidence", PERIODIC)["records"]
    ages = load(base / FOLDER / "ages", REFERENCE)["records"]
    stream = load(base / AREA / "stream", REGISTER)
    notices = caution_dates(original)
    before, paired = [], []
    for record, newer, age, result in zip(batch["records"], after, ages, prior, strict=True):
        old = earlier_month(record, age, papers, notices)
        require(month(newer, age, frozen, notices) == result, "Different new-side decision")
        pair = link(record, newer, age, stream["versions"][record[3]], old, result)
        before.append(old)
        paired.append(pair)
    require(len(paired) == len({(r["issuer"], r["cutoff"]) for r in paired}) == 2487
            and Counter(r["difference"] for r in paired) ==
            {"same_sign": 1742, "opposite": 357, "addition": 351, "new_gap": 37}
            and sum(x["unmarked"][1] for x in paired) == 1080, "Changed original paired months")
    return dict(before=before, paired=paired)
