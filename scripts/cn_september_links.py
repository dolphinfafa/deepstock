"""Validate the independent September grids before any provider comparison. Keep earlier vetoes."""
from __future__ import annotations

from collections import Counter

from scripts.capture_cn_comparative_documents import INVENTORY, ROOT
from scripts.capture_cn_comparative_supplement import EXTRA
from scripts.cn_comparative_fields import HELD_SOURCES, READERS
from scripts.cn_prior_sample import open_register
from scripts.cn_prior_text import VERSIONS
from scripts.cn_release_stream import DIGEST
from scripts.cn_september_attribution import SCALES, compare, original
from scripts.report_cn_advanced_evidence import LOCKS, pin, require
from scripts.report_cn_prior_readings import expanded
from scripts.report_cn_september_attribution import cohort


HELD = {
    "server": "32d3aaf445380516485ade96ab0f6b7708c3d67e906a34582fec99b8fcd6c578",
    "previous": "d149bb7f8fe628d23f59cb50e6e8304f47caa980b7079d9ed2162f0a90f7d81b",
    "large": "66217d44550a650fa3e22507cedddc0835cedb1728e3004fd238df0ed8045ead",
}
PREFIX = "ba9eb2b3a2becb7c95cdadedd7ff56b3d49dd5a7afb2f773b304e2f312463e8e"
POSITIVE = {"additional", "confirmed"}


def outcome(row, finding):
    """Recompute every acceptance and conflict which reached the attribution equation."""
    status = finding["result"]
    if "findings" not in finding:
        require(status not in POSITIVE | {"arithmetic", "conflict", "issuer"} and "comparison" not in finding,
                "Accepted a grid without signed positions")
        return None
    results, scale = finding["findings"], finding["scale"]
    readings = results["amounts"]
    require(len(readings) == 3 and all(len(a) == 4 and all(DIGEST.fullmatch(v) for v in a) for a in readings)
            and len(results["balanced"]) == 4 and all(type(v) is bool for v in results["balanced"])
            and type(results["negative_zero"]) is bool and row["complete"] and finding["grid"] == "matched"
            and scale in SCALES.values() and finding["issuer"] == [["valid", scale]] * 2,
            "Different allocation, scope, issuer or currency")
    proof = finding["proof"]
    pages = [p[0] for p in proof]
    require(0 < len(pages) <= 3 and pages == list(range(pages[0], pages[0] + len(pages)))
            and 0 < pages[0] <= pages[-1] <= row["pages"] and all(DIGEST.fullmatch(p[1]) for p in proof),
            "Wrong physical source pages")
    heads = finding["headings"]
    a, b = [heads[k] for k in READERS]
    positions = finding["trace"]["positions"]
    require(a == b and len(a) == 1 and a[0][:2] == [pages[0], "exact"] and DIGEST.fullmatch(a[0][2])
            and len(positions) == 4 and "tokens" not in finding["trace"] and all(
                DIGEST.fullmatch(p["source"]) and DIGEST.fullmatch(p["name"]) and p["location"][0] in pages
                and 1 <= len(p["label"]) <= 2 and all(loc[0] in pages for loc in p["label"]) for p in positions),
            "Unverified header, merged label or position")
    check = compare(row, results)
    reason = ("arithmetic" if not all(results["balanced"]) or results["negative_zero"]
              else "conflict" if any(check[k] for k in ("current_conflict", "prior_conflict", "competing"))
              else "issuer" if row["status"] != "direct" else "confirmed" if check["common"] else "additional")
    require(check == finding["comparison"] and status == reason, "Changed comparison or grid acceptance")
    return readings[1][2:]


def other_reading(row, pair):
    """A single competing current or comparative defeats the extra field, even if it appeared in one reader."""
    for name in READERS:
        for role in [row[name]["cells"], row["physical"]["readers"][name]]:
            for candidate in role:
                if candidate[3] != pair[0] or candidate[4] and candidate[4] != pair[1]:
                    return True
    return False


def restriction(row, checked, pair):
    if row["status"] != "direct" or checked["publisher"] != "direct":
        return "issuer"
    if checked["label"] != "unmarked":
        return "version"
    if not row["complete"] or not checked["complete"] or not row["physical"]:
        return "incomplete"
    if (set(checked["warnings"]) | set(checked["native_warnings"])) - {"no_shared_column"}:
        return "warning"
    if checked["scope_blocked"] or checked["signed_blocked"]:
        return "position"
    if other_reading(row, pair):
        return "other_amount"
    return "clear"


def assess(record, native, full, checked, group):
    require(record["cohort"] == group and record["period"] == checked["period"] == native["period"]
            and record["code"] == native["code"] == checked["code"] and record["status"] == native["status"]
            and record["record"] == pin(native) and record["registered"] == pin(full) == checked["source_record"]
            and record["source"] == native["source"] == checked["source"] and record["native"] == native["proof"]
            and record["previous"] == original(native), "Different original or reporting subject")
    require((native != full) == (record["result"] == "legacy"), "Legacy reading substituted")
    pair = outcome(native, record)
    mark = record["result"]
    reason = "unavailable"
    if mark in POSITIVE:
        current, previous = pair
        fields = checked["combined"]
        require(fields["current"] in (None, current) and fields["compared"] in (None, previous)
                and (mark == "confirmed") == bool(fields["compared"]), "Different retained comparison")
        reason = restriction(native, checked, pair)
    position = record["trace"]["positions"][1]["location"] if mark in POSITIVE else None
    return dict(review=pin(record), cohort=group, result=mark, status=reason, address=position,
                pair=pair if reason == "clear" and mark == "additional" else None)


def verify(base, key, scope, source, archive, papers):
    reading, ledger = source
    rows = archive["records"]
    data = open_register(base / ROOT / "september", key)
    require(data["host"] == archive["host"] == ("server" if scope == "server" else "quantitative")
            and data["scope"] == scope and pin(archive) == data["archive"] == reading
            and data["ledger"] == ledger == pin(archive["ledger"]) and data["versions"] == VERSIONS
            and data["examined"] == len(rows) and not data["provider_values_used"]
            and all(data[k] == v for k, v in LOCKS.items())
            and data["records"].keys() == {p for p, r in rows.items() if r["period"].endswith("0930")},
            "Changed September archive, host or selection")
    records = data["records"]
    if scope in HELD:
        require(key == HELD[scope] and source == HELD_SOURCES[scope], "Changed held register")
    elif scope == "additional":
        first = {p: {k: v for k, v in records[p].items() if k != "registered"}
                 for p in sorted(rows)[:7680] if p in records}
        require(len(rows) == INVENTORY[scope][0] and len(first) == 2128 and pin(first) == PREFIX,
                "September prefix no longer matches")
    else:
        require(scope == EXTRA and len(rows) == 4, "Unknown supplemental group")
    full = expanded(archive)
    return {p: assess(records[p], r, full[p], papers[p], cohort(scope, i, r))
            for i, (p, r) in enumerate(sorted(rows.items())) if p in records}


def counts(rows):
    return dict(reports=len(rows), outcomes=Counter(r["result"] for r in rows.values()),
                controls=Counter(r["status"] for r in rows.values() if r["result"] in POSITIVE),
                extra=Counter(r["cohort"] for r in rows.values() if r["pair"]))
