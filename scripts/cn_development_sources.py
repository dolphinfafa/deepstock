"""Reconcile dated evidence classes without turning documentary support into a provider observation."""
from __future__ import annotations

from collections import Counter

from scripts.cn_release_stream import DIGEST, roles
from scripts.report_cn_dated_repairs import AREA, COVERAGE, REGISTER, STREAM, load, pin, require, keyed
from scripts.report_cn_preceding_comparison import EARLIER, STRICT
from scripts.report_cn_advanced_physical import FOLDER as ADVANCED, PHYSICAL
from scripts.report_cn_advanced_context import PROOF as NOTICES
from scripts.report_cn_documentary_dates import MISSING, inspect as recompute_gaps
from scripts.report_cn_original_witnesses import FOLDER as REPORTS, BASELINE
from scripts.report_cn_unresolved_evidence import CORROBORATION, CHANGES
from scripts.report_cn_excerpt_dates import REGION, FOLDER as EXCERPTS, CHECKED

DATED = "0e97f44ce9966dc0fecae6f31f560a65a3c5e691f5234ef20d73a6d38ba96e7b"
UPDATES = "2d3b2d1fef3e8de274910b31d6520123452012a38ba76f03aa60142bb45720bc"
SOURCES = [REGISTER, STREAM, STRICT, PHYSICAL, NOTICES, DATED, BASELINE, CORROBORATION, CHANGES, CHECKED, UPDATES]
ADVANCES = {"new_period_addition", "advanced_period", "new_gap"}
MISSING_INCOME = {"absent", "new_gap", "still_incomplete"}
ADDED = {"same_period_addition", "new_period_addition"}
EVIDENCE = {"primary_pair", "primary_annual_cell", "same_day", "same_day_tie", "other_original",
            "dated_excerpt", "advanced_clear", "advanced_exact", "advanced_notice"}


def all_sources(base, *, rebuild=False):
    repairs = load(base / AREA / "repairs", REGISTER)
    pairs = load(base / EARLIER / "strict", STRICT)["records"]["paired"]
    advanced = load(base / ADVANCED / "physical", PHYSICAL)["records"]["strict"]
    notices = load(base / ADVANCED / "context", NOTICES)["records"]
    missing = recompute_gaps(base) if rebuild else load(base / MISSING / "documentary_dates", DATED)
    require(pin(missing) == DATED and repairs["upstream"][0] == STREAM, "Changed documentary or release inputs")
    initial = load(base / REPORTS / "comparison", BASELINE)["records"]
    later = load(base / REPORTS / "corroboration", CORROBORATION)["records"]
    changes = load(base / REPORTS / "signed_changes", CHANGES)["records"]
    excerpt = load(base / EXCERPTS / "review", CHECKED)["records"]
    claims = load(base / REGION / "checked", UPDATES)["records"]
    receipt = keyed(repairs["records"], "code", "cutoff")
    require(Counter(v["status"] for v in receipt.values()) == COVERAGE, "Changed source classes")
    inputs = {}
    for name, rows, count in (
            ("pairs", pairs, 2487), ("newer", advanced, 2487), ("notices", notices, 14),
            ("docs", missing["originals"], 240), ("review", missing["retrospective"], 240),
            ("initial", initial, 2027), ("later", later, 2027), ("changes", changes, 41), ("excerpt", excerpt, 39)):
        collection = keyed(rows, "issuer" if name in ("pairs", "newer", "notices") else "code", "cutoff")
        require(len(collection) == count and collection.keys() <= receipt.keys(), "Outside dated population")
        inputs[name] = collection
    require(inputs["pairs"].keys() == inputs["newer"].keys() and inputs["notices"].keys() <= inputs["pairs"].keys()
            and inputs["docs"].keys() == inputs["review"].keys()
            and inputs["initial"].keys() == inputs["later"].keys() and inputs["changes"].keys() <= inputs["later"].keys()
            and inputs["excerpt"].keys() <= inputs["later"].keys()
            and len(claims) == 4 and {(r["code"], r["cutoff"]) for r in claims} ==
            {k for k, v in inputs["excerpt"].items() if v["previous"] == "earlier_day"},
            "Different component groups")
    return receipt, repairs["references"], inputs


def gap(original, note, public, cutoff, normal):
    refs = original["terms"]
    require(original["cutoff"] == cutoff and normal == note["normal_quoted"], "Changed quoted subset")
    if not refs:
        require(not public and original["status"] == "annual_unavailable" and note["mode"] in
                ("annual_same_day", "annual_later"), "Unknown missing annual")
        return "annual_unavailable"
    require(original["status"] == "documentary_only" and public == original["signed"] and DIGEST.fullmatch(public)
            and roles(refs["current"]["period"]) == {k: v["period"] for k, v in refs.items()},
            "Different signed documentary total")
    for term in refs.values():
        require(term["period"] < term["published"] < cutoff and DIGEST.fullmatch(term["token"])
                and term["citations"] and term["citations"][0]["issued"] == term["published"]
                and all(term["published"] <= t["issued"] < cutoff for t in term["citations"]),
                "Undated or unavailable documentary role")
    return "documentary_caution" if note["cautions"] else "documentary_other"


def supplemental(old, supported, change, extra, state, normal):
    require(old["total"] == state[2]["joined"] and old["normal"] == supported["normal"] == normal
            and supported["proof"] == pin(old) and old["terms"].keys() == supported["terms"].keys()
            and {k: [v["period"], v["publication"], v["amount"]] for k, v in old["terms"].items()}
            == {v[0]: v[1:4] for v in state[1]["joined"]}, "Changed same-period fiscal terms")
    fields = list(supported["terms"].values())
    unique = all(v["match"] == "same" for v in fields)
    tied = all(v["match"] in ("same", "tie_same") for v in fields)
    covered = all(v["match"] in ("same", "tie_same") or
                  v["supplemental"] in ("same", "annual_sum") for v in fields)
    require((extra is None) == covered and (not extra or extra["normal"] == normal),
            "Unreconciled alternative sources")
    revised = unique and any(v["after"] and v["last"] == "different" for v in fields)
    require(revised == bool(change and change["change"] == "later_change")
            and (not change or change["total"] == state[2]["joined"] and change["source"] == pin(old)),
            "Different dated correction")
    if extra:
        level = "dated_excerpt" if extra["excerpt_only"] else extra["previous"]
    else:
        level = "same_day" if unique else "same_day_tie" if tied else "other_original"
    checks = dict(revised=revised, multiple=any(len(v["exact"]) > 1 for v in fields),
                  marked=any(v["marked"] for v in fields), direct=all(v["direct"] for v in fields),
                  conflict=bool(extra and extra["quarter_conflict"]))
    return level, [k for k, v in checks.items() if v]


def transition(pair, fresh, notice, signature, state, history):
    _, components, signed, _ = state
    require(pair["version"] == fresh["version"] == signature and pair["signed"] == signed
            and history == pair["history"] == fresh["history"]
            and pair["periods"] == [components[k][0][1] for k in ("1", "joined")]
            and pair["periods"][0] < pair["periods"][1] and pair["exact"][1] == fresh["exact"]
            and pair["unmarked"][1] == fresh["unmarked"], "Changed transition history or month")
    require((fresh["degree"] == "no_exact") == bool(notice), "Missing advanced notice decision")
    if notice:
        require(not pair["exact"][1] and any(v[:3] == [notice["role"], notice["period"], notice["stamp"]]
                                            for v in components["joined"]), "Different advanced term")
    if fresh["unmarked"]:
        require(fresh["exact"], "Clear without an exact reading")
        level = "advanced_clear"
    elif fresh["exact"]:
        level = "advanced_exact"
    elif notice and notice["same"] and notice["other_roles"]:
        level = "advanced_notice"
    else:
        level = "advanced_incomplete"
    tags = []
    if all(pair["exact"]):
        tags.append("both_exact")
    if all(pair["unmarked"]):
        tags.append("both_clear")
    if pair["difference"] == "opposite":
        tags.append("period_sign")
    return level, tags


def classification(row, signature, state, receipt, evidence, parts, normal):
    code, cutoff, history, _, group = row[:5]
    key = code, cutoff
    item = receipt.pop(key, None)
    if not item:
        require(history == "original_complete" and not group, "Unmatched original exception")
        return "base", "", []
    ref = evidence[item["evidence"]]
    require(pin(ref) == item["evidence"] and ref[0] == signature and history == item["history"]
            and bool(item["documentary_sum"]) == bool(ref[1]), "Wrong fiscal proof")
    tag = item["status"]
    flags = ["prior_caution"] if item["cautions"] else []
    if history in ADVANCES:
        level, details = transition(parts["pairs"].pop(key), parts["newer"].pop(key),
                                    parts["notices"].pop(key, None), signature, state, history)
        flags.extend(details)
    if history in MISSING_INCOME:
        review = parts["review"].pop(key)
        level = gap(parts["docs"].pop(key), review, item["documentary_sum"], cutoff, normal)
        flags.append(review["mode"])
    elif history == "same_period_addition":
        if group:
            if group in ("strong", "label"):
                require(item["documentary_sum"] == state[2]["joined"] and item["strong_columns"] == (group == "strong"),
                        "Wrong primary calculation")
                level = "primary_pair"
            else:
                require(group in ("unresolved", "annual_only", "release"), "Unknown primary class")
                level = {"annual_only": "primary_annual_cell", "release": "primary_release",
                         "unresolved": "primary_incomplete"}[group]
            flags.append(group)
        else:
            level, details = supplemental(parts["initial"].pop(key), parts["later"].pop(key),
                                          parts["changes"].pop(key, None), parts["excerpt"].pop(key, None),
                                          state, normal)
            flags.extend(details)
    else:
        require(history in ADVANCES, "Unknown exception")
    return level, tag, flags
