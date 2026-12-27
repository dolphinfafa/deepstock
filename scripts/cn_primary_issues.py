"""Bind unresolved primary months to their signed dated inputs and every visible public version."""
from __future__ import annotations

from collections import Counter

from deepstock.research.portfolio.adapters.cn import exchange_symbol
from scripts.cn_native_components import ORIGINAL, selection
from scripts.cn_release_stream import DIGEST, day, roles
from scripts.report_cn_advanced_periods import relative
from scripts.report_cn_component_catalog import plan
from scripts.report_cn_component_coverage import observation
from scripts.report_cn_component_geometry import GOOD
from scripts.report_cn_component_grid import GRID, grid
from scripts.report_cn_component_profiles import conditions
from scripts.report_cn_dated_repairs import keyed, load, pin, require
from scripts.report_cn_development_evidence import INCOME, RESULT
from scripts.report_cn_development_income import TARGET, verify
from scripts.report_cn_revised_amounts import REVIEW, reviewed

FOCUS = "42095cfe185ff595baabbf1183a320034f724f70dcdebb111dc09a71aa166786"
FILES = "21c10d6ecead0230b32b740c15a138606786194760737a9d35407b37e98ec0d2"
INPUTS = [RESULT, INCOME, GRID, REVIEW, ORIGINAL, FOCUS, FILES]
LEVELS = {"primary_pair": 2961, "primary_annual_cell": 54, "primary_incomplete": 357, "primary_release": 322}
UNRESOLVED = {"primary_incomplete", "primary_release"}


def reconcile(row, state, source, previous, level):
    code, cutoff, change, _, group = row[:5]
    parts = source["parts"]
    require([source["c"], source["cut"]] == [code, cutoff] and code == state[0] and not state[3]
            and change == "same_period_addition" and not state[2]["1"] and state[2]["joined"] == source["signed"]
            and DIGEST.fullmatch(source["signed"]), "Displaced dated amount or observation")
    actual = {k: [v["period"], v["stamp"], v["token"]] for k, v in parts.items()}
    require(len(parts) == len(state[1]["joined"]) == 3 and "current" in parts
            and actual == {v[0]: v[1:4] for v in state[1]["joined"]}
            and roles(parts["current"]["period"]) == {r: d[0] for r, d in actual.items()}
            and all(day(p) < day(d) < day(cutoff) <= "20201130" and DIGEST.fullmatch(t)
                    for p, d, t in actual.values()), "Wrong component, stamp or fiscal role")
    if previous:
        require([previous["code"], previous["cut"]] == [code, cutoff], "Wrong original evaluation")
        if previous["primary"] in GOOD:
            expected, kind = "primary_pair", "strong" if previous["columns"] else "label"
        elif previous["annual"] in GOOD:
            expected, kind = "primary_annual_cell", "annual_only"
        else:
            expected, kind = "primary_incomplete", "unresolved"
    else:
        expected, kind = "primary_release", "release"
    require((level, group) == (expected, kind), "Different prior evidence classification")


def bind(code, cutoff, component, identities, docs, files):
    period, stamp, token = (component[k] for k in ("period", "stamp", "token"))
    require(day(period) < day(stamp) < day(cutoff) <= "20201130" and DIGEST.fullmatch(token),
            "Wrong dated component")
    releases = []
    for published, title, grade, path in component["releases"]:
        identity, doc = identities[path], docs[path]
        company = exchange_symbol(code, published)[:6]
        require(day(period) < day(published) < day(cutoff) and published == path[10:20].replace("-", "")
                == doc["date"] == identity["day"] and identity["code"] == company and identity["period"] == period
                and title == identity["status"] and title in {"unmarked", "revised", "cancelled"}
                and DIGEST.fullmatch(doc["digest"]), "Cross-issuer, future or misdated paper")
        spec = [company, period, published, doc["digest"]]
        require(files.setdefault(path, spec) == spec, "Ambiguous document role or version")
        releases.append([published, path, title])
    flag, visible = relative(releases, stamp, cutoff)
    require(visible == releases, "Release clock moved")
    return dict(position=flag, **component)


def scope(base):
    current = load(base / TARGET / "review", RESULT)
    income = load(base / TARGET / "income", INCOME)
    verify(income)
    rows = grid(base)["entries"]
    normal = conditions(rows)["normal_quoted"]
    old = reviewed(base)
    _, initial, _, labels = selection(base)
    inner = keyed(labels, "code", "cut")
    original = keyed([r for r in old["reviewed"] if r["cohort"] == "strict"], "c", "cut")
    _, candidates, table, _ = plan(base)
    replay = [observation(r, table, old["documents"]) for r in candidates if r["category"] == "strict"]
    require(keyed(replay, "c", "cut") == original and len(original) == 3694
            and len(inner) == 3372 and all(original[r["c"], r["cut"]] == r for r in initial),
            "Changed publication or field assessment")
    files, records, frozen = {}, [], []
    counted = Counter()
    for i, history, tag, level, warnings in current["retrospective"]:
        if level not in LEVELS:
            continue
        row = rows[i]
        code, cut = key = tuple(row[:2])
        c, d, index = income["records"][i]
        signature, state = income["states"][index]
        require(key == (c, d) and row[2] == history, "Wrong source state")
        source, earlier = original.pop(key), inner.pop(key, None)
        reconcile(row, state, source, earlier, level)
        counted[level] += 1
        if level not in UNRESOLVED:
            continue
        frozen.append([code, cut, history, tag, level, warnings])
        parts = {r: bind(code, cut, x, old["identities"], old["documents"], files)
                 for r, x in source["parts"].items()}
        if earlier:
            require(all(t["position"] == "sole" for t in parts.values()), "Wrong release group")
        records.append(dict(code=code, cutoff=cut, level=level, normal=bool(normal[i]), state=signature,
                            signed=source["signed"], parts=parts, issues=source["issues"], earlier=earlier))
    require(not original and not inner and counted == LEVELS and pin(frozen) == FOCUS and len(records) == 679
            and len({r["code"] for r in records}) == 111 and sum(r["normal"] for r in records) == 531
            and len(files) == len({v[3] for v in files.values()}) == 573 and pin(files) == FILES,
            "Changed primary sample, issuer, cutoff or document assignment")
    return records, dict(sorted(files.items()))
