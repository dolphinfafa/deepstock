"""Verify signed amounts of visible C1 revisions independently, with no panel mutation."""
from __future__ import annotations

from scripts.report_cn_original_witnesses import BASELINE, REVISIONS, FOLDER, DEFAULT, SAFETY, load, require, pin, persist
from scripts.report_cn_later_releases import LETTER, NOTICE, read_original, stores, find_row, notice, supplemental
from scripts.report_cn_other_controls import CONFIRMED, ROOT
from scripts.report_cn_other_leads import compact, period_head
from scripts.report_cn_other_additions import history, amount, DEVELOPMENT, total
from scripts.cn_prior_annual_fields import document, signed
from collections import Counter
from pathlib import Path
import argparse
import json

CORROBORATION = "201f3caa5ef350c99e49b870e1d5c706032a5666adccf615feaf53a32ce4706c"
SELECTION = "81e164bbcc805313343a1c2359dce86d69fea03a8ac2982b585b9e03309a2cd3"
REPORTED = "464a9790de7786a8c8fdb91972b21bc5661ca8feb264bb84ec5f45e734bf0256"
NEEDED = {"annual", "current", "interim"}


def cases(rows, copies):
    """Account for every unequal term and keep the converse chronology separate."""
    out = []
    exceptions = Counter()
    for r, x in zip(rows, copies, strict=True):
        require(pin(r) == x["proof"] and r["terms"].keys() == x["terms"].keys() == NEEDED,
                "Wrong signed witness")
        roles = []
        for role, t in x["terms"].items():
            if t["different"]:
                exceptions[t["match"] + "_" + t["last"]] += 1
            if t["match"] == "same" and t["last"] == "different" and t["after"]:
                roles.append((role, "later_change"))
            elif t["match"] == "different":
                require(t["last"] == "same" and t["after"] and t["first"] == "different", "Wrong converse case")
                roles.append((role, "later_matches"))
        if not roles:
            continue
        require(len(roles) == 1, "Multiple affected terms")
        role, change = roles[0]
        t = x["terms"][role]
        v = r["terms"][role]
        require(all(t2["match"] == "same" for name, t2 in x["terms"].items() if name != role)
                and len(t["exact"]) == 1 and t["exact"] == t["first_paths"] and len(t["last_paths"]) == 1
                and v["days"] == sorted(set(v["days"])) and v["days"][0] == v["publication"]
                and v["days"][-1] < r["cutoff"] and v["added"] and len(v["days"]) in (2, 3),
                "Nonunique amount or chronology")
        out.append(dict(code=r["code"], cutoff=r["cutoff"], period=v["period"], role=role,
                        change=change, normal=r["normal"], series=v["series"], days=v["days"], source=pin(r)))
    return out, exceptions


def four_columns(pages, page):
    """000030 prints current group, current company, prior group and prior company."""
    text = pages[page-1]
    head = compact(pages[page-2])[-210:] + compact(text) if page == 41 else compact(text)
    period_head(head, ["\u5229\u6da6\u8868", "\u7f16\u5236\u5355\u4f4d:\u5e7f\u4e1c\u76db\u6da6\u96c6\u56e2\u80a1\u4efd\u6709\u9650\u516c\u53f8", "2010\u5e741-12\u6708",
                               "\u5355\u4f4d:(\u4eba\u6c11\u5e01)\u5143", "\u672c\u671f\u91d1\u989d\u4e0a\u671f\u91d1\u989d\u9879\u76ee\u5408\u5e76\u6bcd\u516c\u53f8\u5408\u5e76\u6bcd\u516c\u53f8", "\u4e00\u3001\u8425\u4e1a\u603b\u6536\u5165",
                               "\u4e94\u3001\u51c0\u5229\u6da6", "\u5f52\u5c5e\u4e8e\u6bcd\u516c\u53f8\u6240\u6709\u8005\u7684\u51c0\u5229\u6da6", "\u5c11\u6570\u80a1\u4e1c\u635f\u76ca\u516d\u3001\u6bcf\u80a1\u6536\u76ca"])
    net = find_row(text, "\u4e94\u3001\u51c0\u5229\u6da6(\u51c0\u4e8f\u635f\u4ee5\u201c-\u201d\u53f7\u586b\u5217)", 4)
    parent = find_row(text, "\u5f52\u5c5e\u4e8e\u6bcd\u516c\u53f8\u6240\u6709\u8005\u7684\u51c0\u5229\u6da6", 4)
    require(net == parent, "Different four-column totals")
    return parent[0]


def split_year(pages):
    """600844's statement continues on page 57."""
    period_head(compact(pages[55]), ["\u5408\u5e76\u5229\u6da6\u8868", "2019\u5e741-12\u6708", "\u5355\u4f4d:\u5143\u5e01\u79cd:\u4eba\u6c11\u5e01",
                                    "\u9879\u76ee\u9644\u6ce82019\u5e74\u5ea62018\u5e74\u5ea6", "\u4e00\u3001\u8425\u4e1a\u603b\u6536\u5165"])
    text = pages[56]
    period_head(compact(text), ["\u4e94\u3001\u51c0\u5229\u6da6", "(\u4e8c)\u6309\u6240\u6709\u6743\u5f52\u5c5e\u5206\u7c7b", "1.\u5f52\u5c5e\u4e8e\u6bcd\u516c\u53f8\u80a1\u4e1c\u7684\u51c0\u5229\u6da6",
                               "2.\u5c11\u6570\u80a1\u4e1c\u635f\u76ca"])
    label = "(\u51c0\u4e8f\u635f\u4ee5\u201c-\u201d\u53f7\u586b\u5217)"
    net = find_row(text, "\u4e94\u3001\u51c0\u5229\u6da6" + label, 2)
    group = find_row(text, "1.\u5f52\u5c5e\u4e8e\u6bcd\u516c\u53f8\u80a1\u4e1c\u7684\u51c0\u5229\u6da6" + label, 2)
    minority = find_row(text, "2.\u5c11\u6570\u80a1\u4e1c\u635f\u76ca" + label, 2)
    require(all(v == a+b for v, a, b in zip(net, group, minority, strict=True)), "Unbalanced annual allocation")
    return group[0]


def annual(data, tag, d, register):
    code = d["issuer"]
    page = register["pages"][1]
    require(d["period"].endswith("1231") and register["source"] == data["source"] and register["amount"],
            "Unexpected annual source")
    results = document(data, code, d["period"], tag)
    require(results["complete"] and not any(results["conflict"]), "Unverified annual cells")
    values = []
    for engine in ("pypdf", "pdfium"):
        pages = data["pages"][engine]
        if code == "000030":
            require(page in (41, 42) and d["period"] == "20101231", "Wrong combined grid")
            value = four_columns(pages, page)
        elif code == "600844":
            require(page == 57 and d["period"] == "20191231", "Wrong split statement")
            value = split_year(pages)
        else:
            cells = [t for t in results[engine]["cells"] if t[2] == "statement"]
            require(len(cells) == 1 and cells[0][0] == page and results["common"]
                    and [page, "statement", cells[0][3]] in results["common"], "Unidentified statement")
            tokens = signed(pages[page-1].splitlines()[cells[0][1]-1])
            require(len(tokens) == 2 and amount(tokens[0]) == cells[0][3], "Mismatched statement columns")
            value = tokens[0]
            if code == "000511":
                require(supplemental(pages, code) == amount(value), "Annual identity remains unresolved")
        values.append(value)
    require(values[0] == values[1] and amount(values[0]) == register["amount"], "Annual evidence disagrees")
    return values[0]


def interim(letter, previous):
    """Verify both four-column allocations before reading the signed 1-9 month cells."""
    receipts, recovered = [], []
    for engine in ("pypdf", "pdfium"):
        pages = letter["pages"][engine]
        receipts.append(notice(pages))
        result = [find_row(pages[n], "1.\u5f52\u5c5e\u4e8e\u6bcd\u516c\u53f8\u6240\u6709\u8005\u7684\u51c0\u5229\u6da6", 4)[2] for n in (30, 31)]
        recovered.append(result)
    require(receipts[0] == receipts[1] == previous["checks"] and recovered[0] == recovered[1]
            and [amount(x) for x in recovered[0]] == [x["amount"] for x in receipts[0]], "Interim disagreement")
    return recovered[0]


def originals(base, paths, control, docs, rev, audited):
    roots = stores(base)
    letter, tag = read_original(base, roots, NOTICE, LETTER)
    require(tag == rev["notice"]["text"] and letter["source"] == LETTER, "Changed correction notice")
    figures = interim(letter, rev["notice"])
    values = {}
    for path in sorted(paths):
        d = docs[path]
        sha, _, hosts = control["held"][path]
        require(hosts == ["server"] and (d["identity"] == "direct" or d["issuer"] == "000511"),
                "Wrong holding computer or missing identity")
        data, proof = read_original(base, roots, path, sha)
        if d["period"].endswith("1231"):
            value = annual(data, proof, d, rev["prior"][path])
        else:
            require(d["issuer"] == "600671" and d["period"] == "20180930" and rev["reports"][path]["source"] == sha,
                    "Wrong interim statement")
            value = figures[("20181030", "20190828").index(d["day"])]
        require(amount(value) == audited[path]["current"], "Signed original differs from the independent reading")
        values[path] = value
    return values


def sign(x):
    return "positive" if x > 0 else "negative" if x < 0 else "zero"


def signed_total(cells):
    require(cells.keys() == NEEDED and all(type(x) is int for x in cells.values()), "Missing signed fen")
    return cells["annual"] + cells["current"] - cells["interim"]


def check_terms(row, index, values):
    """Rebuild the original dated stream for all 6,081 terms before any sensitivity arithmetic."""
    raw, original = {}, []
    for role, v in row["terms"].items():
        path = index[row["code"], v["period"], "joined"]
        eligible = [r for r in path if r[0] < row["cutoff"]]
        require(eligible and eligible[-1][:2] == [v["publication"], v["amount"]]
                and (("1" not in eligible[-1][2]) == v["added"]), "Changed supplier release")
        raw[role] = values[v["amount"]]
        original.append([role, v["period"], *eligible[-1]])
    require(amount(signed_total(raw)) == row["total"] and total(original, values) == signed_total(raw),
            "Original result differs")
    return raw


def compare(case, cells, printed):
    require(len(case["series"]) == len(case["days"]) and case["days"] == sorted(set(case["days"]))
            and all(case["period"] < d < case["cutoff"] for d in case["days"]), "Invalid revision time")
    role, base = case["role"], signed_total(cells)
    versions = []
    for i, path in enumerate(case["series"]):
        new = printed[path]
        adjusted = signed_total({**cells, role: new})
        effect = (new - cells[role]) * (-1 if role == "interim" else 1)
        require(adjusted == base + effect, "Revision direction disagrees")
        versions.append(dict(index=i, day=case["days"][i], path=path, unchanged=adjusted == base,
                             amount=amount(new), delta=amount(effect), total=amount(adjusted),
                             sign=sign(adjusted), change=sign(effect), field_sign=sign(new)))
    early, last = versions[0], versions[-1]
    require(len(versions) >= 2 and early["unchanged"] != last["unchanged"]
            and early["unchanged"] == (case["change"] == "later_change"), "Different dated effect")
    return dict(**case, total=amount(base), original=sign(base), field_sign=sign(cells[role]),
                versions=versions, final=last["sign"], earliest=early["sign"])


def subset(rows):
    return dict(months=len(rows), issuers=len({r["code"] for r in rows}), roles=Counter(r["role"] for r in rows),
                earlier=Counter(r["earliest"] + "_" + r["original"] for r in rows),
                transitions=Counter(r["original"] + "_" + r["final"] for r in rows),
                fields=Counter(r["field_sign"] + "_" + r["versions"][-1]["field_sign"] for r in rows),
                altered=sum(r["original"] != r["final"] for r in rows),
                field_changes=sum(r["field_sign"] != r["versions"][-1]["field_sign"] for r in rows),
                direction=Counter(r["versions"][-1]["change"] for r in rows))


def report(base=DEFAULT, *, save=False, progress=False):
    folder = base / FOLDER
    control = load(base / ROOT / "confirmed", CONFIRMED)
    baseline = load(folder / "comparison", BASELINE)
    rev = load(folder / "revisions", REVISIONS)
    cross = load(folder / "corroboration", CORROBORATION)
    rows = baseline["records"]
    sample, exceptions = cases(rows, cross["records"])
    require(pin(sample) == SELECTION and len(rows) == 2027, "Changed population")
    paths = {k for r in sample for k in r["series"]}
    printed = originals(base, paths, control, baseline["documents"], rev, cross["documents"])
    proof = pin({k: amount(v) for k, v in printed.items()})
    require(proof == REPORTED and len(printed) == 21, "Changed signed reports")
    if progress:
        print("Verified original publications", len(printed), flush=True)
    index, values = history(base, {(r["code"], r["cutoff"]) for r in rows})
    signed_rows = {pin(row): check_terms(row, index, values) for row in rows}
    require(len(signed_rows) == len(rows), "Duplicated calculation")
    if progress:
        print("Verified original supplier totals", len(signed_rows), flush=True)
    checked = [compare(c, signed_rows[c["source"]], printed) for c in sample]
    groups = {}
    for key in ("later_change", "later_matches"):
        group = [r for r in checked if r["change"] == key]
        groups[key] = dict(all=subset(group), normal=subset([r for r in group if r["normal"]]))
    per_issuer = {c: subset([r for r in checked if r["code"] == c]) for c in sorted({r["code"] for r in checked})}
    summary = dict(groups=groups, calculations=len(rows), reports=len(printed), counts=exceptions)
    output = dict(sources=[CONFIRMED, BASELINE, REVISIONS, CORROBORATION, DEVELOPMENT, SELECTION, proof],
                  records=checked, issuers=per_issuer, summary=summary, **SAFETY)
    if save:
        persist(folder / "signed_changes", output)
    return dict(proof=pin(output), **summary, **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT)
    cli.add_argument("--save", action="store_true")
    cli.add_argument("--progress", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
