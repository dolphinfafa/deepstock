"""Cross-check the fiscal caption, issuer and column evidence. No score or return calculation."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import gzip
import json
from pathlib import Path
import re

from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.cn_issuer_directory import catalog
from scripts.cn_public_reports import collect, resolve
from scripts.report_cn_component_catalog import CASES, DOCUMENTS, INVENTORY, PAGES, plan, roots
from scripts.report_cn_component_coverage import measure, observation, path_specs, reading
from scripts.report_cn_correction_evidence import pin
from scripts.report_cn_interim_comparisons import extract, naming, norm
from scripts.report_cn_native_amounts import LAYOUT, YEARS, unique_release
from scripts.report_cn_statement_evidence import require

RAW = "df59b251408a742a1b129c1f0348da10b53cb79b273847de6cdb9b982df767df"
FORMS = {
    "0331": r"(?:\u7b2c?1\u5b63\u5ea6?|1\u5b63)",
    "0630": r"(?:\u534a\u5e74\u5ea6?|\u4e2d\u671f)",
    "0930": r"(?:\u7b2c?3\u5b63\u5ea6?|3\u5b63)",
    "1231": r"(?:\u5e74\u5ea6|\u5ea6)",
}
LEGAL = re.compile(r"^([\u4e00-\u9fffA-Za-z0-9()\u00b7&-]{2,39}\u80a1\u4efd\u6709\u9650\u516c\u53f8)")
INDICATOR = re.compile(r"(?:\u80a1\u7968|\u8bc1\u5238|\u516c\u53f8|A\u80a1|\u80a1\u7968A\u80a1|\u6caa\u5e02|\u6df1\u5e02)\u4ee3\u7801[:(]?([0-9]{6})(?![0-9])")
MARKET = re.compile(r"\u80a1\u7968\u4ee3\u7801|\u8bc1\u5238\u4ee3\u7801|\u666e\u901a\u80a1\u80a1?\u7968|\u6df1\u5733\u8bc1\u5238\u4ea4\u6613\u6240|\u4e0a\u6d77\u8bc1\u5238\u4ea4\u6613\u6240|A\u80a1")
A_SHARE = re.compile(r"(?:00[0123]|60[0135])\d{3}")
HEADER = re.compile(r"^(?:\u516c\u53f8(?:\u7684)?(?:\u6cd5\u5b9a)?(?:\u4e2d\u6587)?(?:\u5168\u79f0|\u540d\u79f0)|\u4e2d\u6587\u540d\u79f0|\u4f01\u4e1a\u540d\u79f0|\u7f16\u5236\u5355\u4f4d|\u62a5\u544a\u5355\u4f4d):?")
NON_NAME = re.compile(r"\u5173\u4e8e|\u5e74\u5ea6\u62a5\u544a|\u81f4:|\u8463\u4e8b\u4f1a|\u5ba1\u8ba1\u62a5\u544a|\u58f0\u660e|\u8bf7|\u62df|\u62a5\u544a\u4e66|\u63d0\u793a|\u672c\u516c\u53f8|\u63a7\u80a1\u80a1\u4e1c|\u91ca\u4e49|\u5b50\u516c\u53f8")
DATING = str.maketrans({"\u039f": "0", "O": "0", "o": "0", "\u25ef": "0", "\u25cf": "0", "\uff2f": "0"})


def caption(pages, period):
    lines = [norm(line) for p in pages[:2] for line in p.splitlines() if line.strip()]
    text = ("|".join(lines)[:1350] + "|" + "".join(lines)[:1350]).translate(YEARS).translate(DATING)
    captions = set()
    for suffix, part in FORMS.items():
        form = r"(?<![0-9])(20[0-2][0-9])\u5e74?" + part + "\u62a5\u544a"
        for hit in re.finditer(form, text):
            captions.add(hit[1] + suffix)
    return "exact" if captions == {period} else "multiple" if period in captions else "other" if captions else "absent"


def legal_name(first):
    """Only a complete, stand-alone corporate name or a name introducing the fiscal caption."""
    candidates = set()
    for raw in first.splitlines()[:50]:
        line = HEADER.sub("", norm(raw))
        hit = LEGAL.match(line)
        if not hit or NON_NAME.search(hit[1]) or hit[1][0].isdigit():
            continue
        rest = line[hit.end():].translate(YEARS).translate(DATING)
        if rest and not re.match(r"20[0-2][0-9]\u5e74?(?:\u5e74\u5ea6|\u5ea6|\u534a\u5e74\u5ea6?|\u4e2d\u671f|\u7b2c?[13]\u5b63\u5ea6?)\u62a5\u544a", rest):
            continue
        candidates.add(hit[1])
    return next(iter(candidates)) if len(candidates) == 1 else None


def identity(pages, code):
    """Standalone page codes and contextual stock rows stay distinct from labeled codes."""
    labels, alone, market = set(), set(), set()
    for n, pg in enumerate(pages[:10]):
        for line in pg.splitlines():
            text = norm(line)
            for item in INDICATOR.findall(text):
                if A_SHARE.fullmatch(item):
                    labels.add(item)
            if n == 0 and A_SHARE.fullmatch(text):
                alone.add(text)
            if MARKET.search(text) and not re.search(r"\u90ae\u7f16|\u90ae\u653f\u7f16\u7801|\u5730\u5740|\u7535\u8bdd|\u4f20\u771f|\u5f00\u6237\u884c", text):
                ids = re.findall(r"(?<![0-9])(?:00[0123]|60[0135])\d{3}(?![0-9])", text)
                market.update(ids)
    if (labels | alone | market) - {code}:
        return "other_code"
    if code in labels:
        return "label"
    if code in alone:
        return "cover"
    return "market_row" if code in market else "absent"


def identifying(pages, entry, period):
    name = legal_name(pages[0])
    return dict(code=entry[0], organization=entry[5], company=pin(name) if name else None,
                caption=caption(pages, period), identifier=identity(pages, entry[0]), status=naming(entry))


DIRECT = {"label", "cover", "market_row"}


def evidence(base):
    folder = base / DOCUMENTS
    layout = json.loads(gzip.decompress((folder / "checks" / (LAYOUT + ".json.gz")).read_bytes()))
    corroboration = json.loads(gzip.decompress((folder / "corroboration" / (RAW + ".json.gz")).read_bytes()))
    require(pin(layout) == LAYOUT and layout["inventory"] == INVENTORY and pin(corroboration) == RAW
            and corroboration["layout"] == LAYOUT, "Changed sources")
    return layout, corroboration


def organizations(groups):
    aliases, proofs = {}, {}
    for (code, _, _), pages in groups.items():
        for params, org, _, sha in pages.values():
            require(code and org and params["stock"] == code + "," + org and aliases.setdefault(code, org) == org,
                    "Changed issuer in historical organization map")
            proofs[pin(params)] = sha
    require(pin(proofs) == PAGES, "Unverified directory pages for organization map")
    return aliases


def review(base, specs, documents, progress=False):
    aliases = organizations(catalog(base / DOCUMENTS))
    stores = roots(base) + [base / DOCUMENTS]
    updated = {}
    identities = {}
    require(specs.keys() == documents.keys(), "Changed reading population")
    for i, (path, (period, entry, wanted)) in enumerate(specs.items(), 1):
        file, sha = resolve(path, stores)
        old = documents[path]
        require(old["digest"] == sha and old["period"] == period, "Changed report identity")
        pages = extract(file)
        require(len(entry) == 5 and entry[0] in aliases, "Unknown historical issuer")
        row = identifying(pages, [*entry, aliases[entry[0]]], period)
        identities[path] = dict(row, period=period, day=old["date"])
        if "earlier" in old:
            updated[path] = old
        else:
            record = reading(pages, period, wanted, secondary=True)
            updated[path] = dict(record, period=period, digest=sha, date=old["date"])
        if progress and i % 100 == 0:
            print(json.dumps(dict(reviewed=i, documents=len(specs))), flush=True)
    return updated, identities


def names_index(identities):
    mapped = defaultdict(set)
    anchors = defaultdict(list)
    for path, item in identities.items():
        name = item["company"]
        if not name:
            continue
        issuer = (item["code"], item["organization"])
        mapped[name].add(issuer)
        if (item["identifier"] in DIRECT and item["caption"] == "exact"
                and item["status"] == "unmarked"):
            anchors[name].append((item["day"], item["period"], path))
    return {name: sorted(entries) for name, entries in anchors.items() if len(mapped[name]) == 1}


def match(path, cutoff, identities, index):
    r = identities[path]
    require(r["day"] < cutoff, "No evidence from cutoff day or later")
    if r["caption"] != "exact":
        return "period", None
    if r["identifier"] in DIRECT:
        return "direct", path
    if r["identifier"] != "absent":
        return "conflict", None
    candidates = index.get(r["company"], [])
    for stamp, period, other in candidates:
        if period == r["period"] or path == other:
            continue
        src = identities[other]
        require(src["code"] == r["code"] and src["organization"] == r["organization"]
                and src["company"] == r["company"] and src["day"] == stamp
                and src["identifier"] in DIRECT and src["caption"] == "exact"
                and src["status"] == "unmarked", "Wrong identity link")
        if stamp < r["day"]:
            return "earlier", other
        if stamp == r["day"]:
            return "same_day", other
        if stamp < cutoff:
            return "subsequent", other
        return "after_cutoff", None
    return "unresolved", None


def linked(observations, identities, raw, updated):
    original = {(r["code"], r["cut"]): r for r in raw["reviewed"]}
    anchors = names_index(identities)
    changes = {(x["c"], x["cut"]): x for x in updated}
    out = []
    for r in observations:
        if not r["complete"]:
            continue
        key = (r["c"], r["cut"])
        other = changes[key]
        check = original[key]
        require(check["cohort"] == r["cohort"] and check["arithmetic"], "Missing signed reading")
        refs = {}
        for role, part in r["parts"].items():
            path = unique_release(part, r["cut"])
            level, proof = match(path, r["cut"], identities, anchors)
            refs[role] = dict(path=path, assessment=level, witness=proof)
        common = all(len(raw["files"][ref["path"]]["corroborated"]) >= 2 for ref in refs.values())
        previous = check["verified"]
        require(common == ("insufficient_common_pages" not in check["problems"]), "Different page criterion")
        out.append(dict(c=r["c"], cut=r["cut"], cohort=r["cohort"], refs=refs, previous=previous, common=common,
                        revised_layout=other["complete"]))
    require(len(original) == len(out) == 3042, "Missing issuer-month")
    return out


def count(rows):
    def enough(r, levels):
        return (r["revised_layout"] and r["common"]
                and {i["assessment"] for i in r["refs"].values()} <= levels)
    direct = {"direct"}
    dated = direct | {"earlier"}
    same = dated | {"same_day"}
    later = same | {"subsequent"}
    proof = [r for r in rows if enough(r, dated)]
    terms = Counter(i["assessment"] for r in rows for i in r["refs"].values())
    return dict(months=len(rows), initial=sum(r["previous"] for r in rows), terms=terms,
                direct=sum(enough(r, direct) for r in rows), or_prior=len(proof),
                or_same_day=sum(enough(r, same) for r in rows), or_subsequent=sum(enough(r, later) for r in rows),
                removed=sum(r["previous"] and not enough(r, dated) for r in rows),
                added=sum(not r["previous"] for r in proof), distinct=len({r["c"] for r in proof}))


def changes(original, checked, matches):
    totals = {}
    for k in CASES:
        rows = [(a, b) for a, b in zip(original, checked, strict=True) if a["cohort"] == k]
        changes = Counter("kept" if x["complete"] and y["complete"] else "lost" if x["complete"]
                          else "added" if y["complete"] else "outside" for x, y in rows)
        totals[k] = dict(layout=changes, identity=count([x for x in matches if x["cohort"] == k]))
    return totals


def report(base, *, progress=False, save=False):
    layout, raw = evidence(base)
    _, rows, grouped, paths = plan(base)
    inventory = collect(list(paths), base / DOCUMENTS, roots(base), "components")
    require(inventory == INVENTORY, "Changed document inventory")
    updated, identities = review(base, path_specs(grouped), layout["documents"], progress)
    checked = [observation(r, grouped, updated) for r in rows]
    original = layout["observations"]
    require([(r["c"], r["cut"], r["cohort"], r["signed"]) for r in original]
            == [(r["c"], r["cut"], r["cohort"], r["signed"]) for r in checked], "Different observations")
    matches = linked(original, identities, raw, checked)
    record = dict(source=LAYOUT, raw=RAW, identities=identities, matches=matches, reviewed=checked, documents=updated,
                  strategy_input_approved=False, holdout_locked=True, outcomes_examined=False)
    if save:
        persist(base / DOCUMENTS / "identity", record)
    return dict(layout=measure(checked), comparison=changes(original, checked, matches),
                names=sum(bool(r["company"]) for r in identities.values()),
                captions=Counter(r["caption"] for r in identities.values()),
                identifiers=Counter(r["identifier"] for r in identities.values()),
                exclusions=Counter(k for r in updated.values() for loc in r.get("excluded", []) for k in loc[-1]),
                digest=pin(record), strategy_input_approved=False, holdout_locked=True, outcomes_examined=False)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--progress", action="store_true")
    cli.add_argument("--save", action="store_true")
    args = cli.parse_args()
    print(json.dumps(report(args.base, progress=args.progress, save=args.save), sort_keys=True))
