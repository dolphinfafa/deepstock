"""Read three signed parent results independently from the retained reports. No panel or estimates."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import gzip
import json
from pathlib import Path
import re
import subprocess
import unicodedata

from deepstock.research.portfolio.adapters.cn import exchange_symbol
from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.cn_public_reports import collect, resolve
from scripts.report_cn_component_catalog import CASES, DOCUMENTS, PRIMARY, WHOLE, plan, roots
from scripts.report_cn_component_coverage import HIGH, observation
from scripts.report_cn_correction_evidence import amount, pin
from scripts.report_cn_interim_comparisons import norm
from scripts.report_cn_statement_evidence import require

LAYOUT = "540629eb62636d1f31d95404f0864cd8dace1f661ab4bf175eb3b0fbc0549d69"
UNITS = re.compile(r"(?<![0-9.,+\-])(-?)([1-9][0-9]{0,2}(?:,[0-9]{3})+|[1-9][0-9]{3,})\.([0-9]{2})(?![0-9.])")
YEARS = str.maketrans({"\u3007": "0", "\u96f6": "0", "\u25cb": "0", "\u4e00": "1", "\u4e8c": "2", "\u4e09": "3", "\u56db": "4", "\u4e94": "5",
                      "\u516d": "6", "\u4e03": "7", "\u516b": "8", "\u4e5d": "9"})
FORMS = {"0331": r"(?:\u7b2c?1\u5b63\u5ea6?|1\u5b63)\u62a5\u544a", "0630": r"(?:\u534a\u5e74\u5ea6?|\u4e2d\u671f)\u62a5\u544a",
         "0930": r"(?:\u7b2c?3\u5b63\u5ea6?|3\u5b63)\u62a5\u544a", "1231": r"(?:\u5e74\u5ea6|\u5ea6)\u62a5\u544a"}


def body(path):
    proc = subprocess.run(["pdftotext", "-raw", str(path), "-"], check=True, timeout=140, capture_output=True)
    return proc.stdout.decode("utf-8").split("\f")


def markers(pages, code, period):
    """Use only cover material for the printed year and form. A code must have clear boundaries."""
    early = norm("".join(pages[:10]))
    cover = norm("".join(pages[:2]))[:1200]
    value = re.compile(r"(?<![0-9])" + re.escape(code) + r"(?![0-9])")
    header = cover.translate(YEARS)
    yr = period[:4]
    pattern = yr + "\u5e74?" + FORMS[period[4:]]
    return dict(printed=bool(value.search(early)), caption=bool(re.search(pattern, header)))


def signed_pages(pages, target):
    """Conservative second extraction. Reject broken signs, suffixes and ambiguous parentheses."""
    hits, locations = set(), defaultdict(list)
    previous = ""
    for pg, page in enumerate(pages, 1):
        for no, source in enumerate(page.splitlines(), 1):
            line = unicodedata.normalize("NFKC", source).replace("\u2212", "-")
            for found in UNITS.finditer(line):
                before = line[:found.start()].rstrip()
                after = line[found.end():].lstrip()
                if (before or previous).endswith(("-", "+", "(", "\u2014", "\u2013")) or after.startswith(("%", ")", "\u2030")):
                    continue
                value = int(found[2].replace(",", "") + found[3])
                if found[1]:
                    value = -value
                if amount(value) == target:
                    hits.add(value)
                    locations[pg].append(no)
            if line.strip():
                previous = line.rstrip()
    require(len(hits) <= 1, "Non-unique signed amount")
    return next(iter(hits), None), [[k, v] for k, v in sorted(locations.items())]


def unique_release(part, cutoff):
    require(part["evidence"] in HIGH and not part["issues"] and len(part["releases"]) == 1,
            "Unsupported source for the direct reconstruction")
    stamp, title, grade, path = part["releases"][0]
    require(grade == part["evidence"] and title == "unmarked" and part["period"] < stamp == part["stamp"] < cutoff
            and path[10:20].replace("-", "") == stamp, "Changed publication, title or role")
    return path


def reading(base, specs, layout, *, progress=False):
    sources = roots(base) + [base / DOCUMENTS]
    results, amounts = {}, {}
    for i, (path, (code, period, token)) in enumerate(sorted(specs.items()), 1):
        native = resolve(path, sources)
        require(native and layout[path]["digest"] == native[1] and layout[path]["period"] == period,
                "Changed filing during separate extraction")
        pages = body(native[0])
        value, found = signed_pages(pages, token)
        marked = markers(pages, code, period)
        direct = layout[path].get("earlier")
        if direct:
            cited = direct["pages"]
        else:
            cited = sorted({x[0] for x in layout[path]["locations"] if any(k[1] == token for k in x[6])})
        matched = sorted(set(cited).intersection(pg for pg, _ in found))
        require(len(set(cited)) >= 2, "Prior extraction did not have two supporting pages")
        results[path] = dict(marked, token=token, found=found, corroborated=matched, original=cited,
                             digest=native[1], code=code, period=period)
        amounts[path] = value
        if progress and i % 200 == 0:
            print(json.dumps(dict(raw_documents=i, total=len(specs))), flush=True)
    return results, amounts


def rebuild(item, checks, amounts):
    terms = {}
    flags = set()
    for role, part in item["parts"].items():
        path = unique_release(part, item["cut"])
        read = checks[path]
        require(read["period"] == part["period"] and part["token"] == read["token"]
                and read["code"] == exchange_symbol(item["c"], part["stamp"])[:6], "Different signed filing")
        value = amounts[path]
        if value is None:
            flags.add("missing_signed_amount")
        else:
            require(type(value) is int and amount(value) == part["token"], "Missing or different signed value")
            terms[role] = value
        if len(read["found"]) < 2:
            flags.add("insufficient_pages")
        if len(read["corroborated"]) < 2:
            flags.add("insufficient_common_pages")
        if not read["printed"]:
            flags.add("no_printed_code")
        if not read["caption"]:
            flags.add("no_cover_period")
    current = item["parts"]["current"]["period"]
    year = str(int(current[:4]) - 1)
    require(item["complete"] and not item["issues"] and item["parts"].keys() == {"current", "interim", "annual"}
            and current[-4:] in ("0331", "0630", "0930") and item["parts"]["annual"]["period"] == year + "1231"
            and item["parts"]["interim"]["period"] == year + current[4:], "Incorrect fiscal chronology")
    if len(terms) == 3:
        signed = terms["annual"] - terms["interim"] + terms["current"]
        require(amount(signed) == item["signed"], "Independent signed reconstruction failed")
    return dict(code=item["c"], cut=item["cut"], cohort=item["cohort"], problems=sorted(flags),
                arithmetic=len(terms) == 3, verified=not flags)


def stats(rows):
    return dict(months=len(rows), arithmetic=sum(x["arithmetic"] for x in rows),
                two_pages=sum("insufficient_pages" not in x["problems"] for x in rows),
                two_common_pages=sum("insufficient_common_pages" not in x["problems"] for x in rows),
                issues=Counter(k for x in rows for k in x["problems"]),
                all_checks=sum(x["verified"] for x in rows),
                issuers=len({x["code"] for x in rows if x["verified"]}))


def report(base, *, save=False, progress=False):
    folder = base / DOCUMENTS
    require(LAYOUT, "Unregistered primary layout reading")
    original = json.loads(gzip.decompress((folder / "checks" / (LAYOUT + ".json.gz")).read_bytes()))
    require(pin(original) == LAYOUT and original["primary"] == PRIMARY and original["membership"] == WHOLE,
            "Wrong document register")
    _, rows, by_key, paths = plan(base)
    require(collect(list(paths), folder, roots(base), "components") == original["inventory"], "Changed files")
    documents = original["documents"]
    cases = [observation(r, by_key, documents) for r in rows]
    require(cases == original["observations"], "Primary layout or date conditions changed")
    approved = [x for x in cases if x["complete"]]
    specs = {}
    for row in approved:
        for part in row["parts"].values():
            path = unique_release(part, row["cut"])
            fields = (exchange_symbol(row["c"], part["stamp"])[:6], part["period"], part["token"])
            require(paths[path][0] == fields[0] and specs.setdefault(path, fields) == fields,
                    "Non-unique original request")
    checks, amounts = reading(base, specs, documents, progress=progress)
    reviewed = [rebuild(item, checks, amounts) for item in approved]
    record = dict(layout=LAYOUT, files=checks, reviewed=reviewed,
                  strategy_input_approved=False, holdout_locked=True, outcomes_examined=False)
    if save:
        persist(folder / "corroboration", record)
    return dict(source=LAYOUT, checks=pin(record), reports=len(checks),
                printed=sum(r["printed"] for r in checks.values()), cover=sum(r["caption"] for r in checks.values()),
                pages=Counter(str(min(2, len(x["corroborated"]))) for x in checks.values()),
                groups={k: stats([x for x in reviewed if x["cohort"] == k]) for k in CASES},
                strategy_input_approved=False, holdout_locked=True, outcomes_examined=False, input_changes=0)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    cli.add_argument("--progress", action="store_true")
    args = cli.parse_args()
    print(json.dumps(report(args.base, save=args.save, progress=args.progress), sort_keys=True))
