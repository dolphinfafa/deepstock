"""Verify both dated reports for the changed or unread last C1 amounts, before any hypothetical substitution."""
from __future__ import annotations

import argparse
from collections import Counter
import json
import unicodedata
from pathlib import Path

from scripts.cn_comparative_titles import directory_symbol
from scripts.cn_prior_annual_fields import document, signed
from scripts.cn_prior_text import VERSIONS, cached
from scripts.report_cn_correction_evidence import MONEY, amount
from scripts.report_cn_other_additions import EVIDENCE, filings, read_revisions
from scripts.report_cn_other_controls import CONFIRMED, DEFAULT, FOLDER, HISTORY, INPUTS, READINGS, ROOT, SAFETY
from scripts.report_cn_other_leads import EXTRA, compact, period_head
from scripts.report_cn_other_readings import DIGEST, PREVIOUS, load, persist, pin, require, resolve, stores
from scripts.report_cn_statement_evidence import URL

BASELINE = "611358f062b8d86e4721029390dd6cad7393dd05750e3e22eda7c827289054d2"
REGISTER = "f22be5159cfefb2ecc6ef4c724916560ef1cedff55a4a743c4c12d8d79c709b9"
ALL = "dcebc19f74ca543b6ed0b670a0a98997e2dd31bbccae1517760502ca723dfcf9"
OPEN = "970ccd686b7c7f0a7c581bd15be8165f518a000b7c412bdd7c742bc466a7e8eb"
NOTICE = "finalpage/2019-08-28/1206654227.PDF"
LETTER = "e56856325e5035126d3409d7bb30ca03476a515d9952b336a181339ae89710b7"
ACTIVE = ("different", "incomplete")


def earlier_register(base, directory, baseline):
    """Read the originally signed tables without consulting a supplier amount."""
    history = load(base / INPUTS / "history", HISTORY)
    sources = {}
    for record in history["records"]:
        for part in record["terms"].values():
            for copy in part["copies"]:
                require(copy == sources.setdefault(copy["path"], copy), "Different copy for the same path")
    require(len(sources) == 411 and pin(sources) == REGISTER, "Different original report periods")
    first = filings(evidence=base / EVIDENCE.name)
    other = read_revisions(first, evidence=base / EVIDENCE.name)
    by_path = {v["source"][len(URL):]: v for v in [*first.values(), *(r for records in other.values() for r in records)]}
    papers = {}
    for path, copy in sources.items():
        row = by_path[path]
        doc = baseline["documents"][path]
        value = row["amount_sha256"] or None
        require(copy["record"] == pin(row) and row["source"] == URL + path and row["period"] == doc["period"]
                and directory_symbol(row["symbol"], row["publication"]) == doc["issuer"]
                and row["publication"] == doc["day"] == copy["date"] and value == copy["amount"]
                and row["document_sha256"] == copy["source"] == directory["held"][path][0]
                and directory["held"][path][2] == ["server"] and (not value or DIGEST.fullmatch(value)),
                "Previous signed evidence changed")
        require(not value or not doc["current"] or value == doc["current"], "Reader and earlier table disagree")
        papers[path] = dict(code=row["symbol"], period=row["period"], day=row["publication"],
                            state=row["state"], basis=row["basis"], proof=pin(row), source=copy["source"],
                            pages=[int(row[k]) if row[k] else None for k in ("first_page", "second_page")],
                            amount=value)
    return papers


def read_original(base, roots, path, sha, *, refresh=False):
    file = resolve(path, roots)
    require(file and file[1] == sha, "Missing publication or changed original bytes")
    area = base.parent / "takeover-20261224" / "filing-readers30"
    folder = next((area / n for n in (*PREVIOUS, *EXTRA, "leads55") if (area / n / (sha + ".json.gz")).is_file()),
                  area / "witnesses56")
    data, proof = cached(file[0], sha, folder, refresh=refresh)
    require(data["readers"] == VERSIONS and not any(data["issues"].values())
            and len(data["pages"]["pdfium"]) == len(data["pages"]["pypdf"]) > 0, "Incomplete original reading")
    return data, proof


def find_row(page, label, count):
    """Require the exact ownership caption and all signed amounts in one row."""
    lines = [x.strip() for x in page.splitlines() if x.strip()]
    found = []
    for i, x in enumerate(lines):
        values = signed(x)
        if len(values) != count:
            continue
        text = unicodedata.normalize("NFKC", x).replace("\u2212", "-")
        match = MONEY.search(text)
        require(match, "Detached sign in row")
        if any(compact("".join(lines[a:i]) + text[:match.start()]) == label for a in range(max(0, i-4), i+1)):
            found.append(values)
    require(len(found) == 1, "Missing or repeated ownership caption")
    return found[0]


def notice(pages):
    """Use the two summaries and both grids on the same 600671 correction."""
    require(len(pages) == 36 and "600671" in compact(pages[0]), "Wrong interim correction")
    period_head(compact(pages[24]), ["2018\u5e74\u7b2c\u4e09\u5b63\u5ea6\u62a5\u544a\u66f4\u6b63\u60c5\u51b5", "\u4e3b\u8981\u8d22\u52a1\u6570\u636e\u66f4\u6b63\u524d", "\u5355\u4f4d:\u5143\u5e01\u79cd:\u4eba\u6c11\u5e01",
                "\u5e74\u521d\u81f3\u62a5\u544a\u671f\u672b(1-9\u6708)", "\u5f52\u5c5e\u4e8e\u4e0a\u5e02\u516c\u53f8\u80a1\u4e1c\u7684\u51c0\u5229\u6da6", "\u4e3b\u8981\u8d22\u52a1\u6570\u636e\u66f4\u6b63\u540e", "\u5355\u4f4d:\u5143\u5e01\u79cd:\u4eba\u6c11\u5e01"])
    period_head(compact(pages[25]), ["\u5e74\u521d\u81f3\u62a5\u544a\u671f\u672b(1-9\u6708)", "\u5f52\u5c5e\u4e8e\u4e0a\u5e02\u516c\u53f8\u80a1\u4e1c\u7684\u51c0\u5229\u6da6"])
    values = []
    for start, status, index in ((30, "\u66f4\u6b63\u524d", 25), (31, "\u66f4\u6b63\u540e", 26)):
        period_head(compact(pages[start-1]), ["\u5408\u5e76\u5229\u6da6\u8868" + status, "\u5355\u4f4d:\u5143\u5e01\u79cd:\u4eba\u6c11\u5e01",
                    "\u9879\u76ee\u672c\u671f\u91d1\u989d(7-9\u6708)\u4e0a\u671f\u91d1\u989d(7-9\u6708)", "\u5e74\u521d\u81f3\u62a5\u544a\u671f\u671f\u672b\u91d1\u989d(1-9\u6708)", "\u4e0a\u5e74\u5e74\u521d\u81f3\u62a5\u544a\u671f\u671f\u672b\u91d1\u989d(1-9\u6708)"])
        pg = pages[start]
        period_head(compact(pg), ["\u4e94\u3001\u51c0\u5229\u6da6", "\u6309\u6240\u6709\u6743\u5f52\u5c5e\u5206\u7c7b", "1.\u5f52\u5c5e\u4e8e\u6bcd\u516c\u53f8\u6240\u6709\u8005\u7684\u51c0\u5229\u6da6", "2.\u5c11\u6570\u80a1\u4e1c\u635f\u76ca"])
        net = find_row(pg, "\u4e94\u3001\u51c0\u5229\u6da6(\u51c0\u4e8f\u635f\u4ee5\u201c-\u201d\u53f7\u586b\u5217)", 4)
        group = find_row(pg, "1.\u5f52\u5c5e\u4e8e\u6bcd\u516c\u53f8\u6240\u6709\u8005\u7684\u51c0\u5229\u6da6", 4)
        minority = find_row(pg, "2.\u5c11\u6570\u80a1\u4e1c\u635f\u76ca", 4)
        summary = find_row(pages[index-1], "\u5f52\u5c5e\u4e8e\u4e0a\u5e02\u516c\u53f8\u80a1\u4e1c\u7684\u51c0\u5229\u6da6", 2)
        require(all(a == b + c for a, b, c in zip(net, group, minority, strict=True))
                and group[2:] == summary, "Summary or allocation disagreement")
        values.append(dict(amount=amount(group[2]), pages=[index, start, start+1], columns=pin([net, group, minority])))
    return values


def supplemental(pages, code):
    if code == "000056":
        period_head(compact(pages[0]), ["\u6df1\u5733\u5e02\u56fd\u9645\u4f01\u4e1a\u80a1\u4efd\u6709\u9650\u516c\u53f8", "2011\u5e74\u5e74\u5ea6\u62a5\u544a"])
        period_head(compact(pages[2]), ["\u80a1\u7968\u4ee3\u7801:000056200056"])
        period_head(compact(pages[3]), ["\u7b2c\u4e09\u8282\u4f1a\u8ba1\u6570\u636e\u548c\u4e1a\u52a1\u6570\u636e\u6458\u8981", "\u516c\u53f8\u672c\u5e74\u5ea6\u4e3b\u8981\u4f1a\u8ba1\u6570\u636e\u548c\u4e1a\u52a1\u6570\u636e\u6458\u8981",
                                        "\u5355\u4f4d:\u4eba\u6c11\u5e01\u5143", "\u9879\u76ee\u91d1\u989d", "\u5f52\u5c5e\u4e8e\u4e0a\u5e02\u516c\u53f8\u80a1\u4e1c\u7684\u51c0\u5229\u6da6"])
        return amount(find_row(pages[3], "\u5f52\u5c5e\u4e8e\u4e0a\u5e02\u516c\u53f8\u80a1\u4e1c\u7684\u51c0\u5229\u6da6", 1)[0])
    if code == "000511":
        require("\u80a1\u7968\u4ee3\u7801000511\u80a1\u7968\u4e0a\u5e02\u8bc1\u5238\u4ea4\u6613\u6240\u6df1\u5733\u8bc1\u5238" in compact(pages[4])
                and "\u94f6\u57fa\u70ef\u78b3\u65b0\u6750\u6599\u80a1\u4efd\u6709\u9650\u516c\u53f8" in compact(pages[4]), "Missing dated publisher")
        period_head(compact(pages[5]), ["2015\u5e742014\u5e74", "\u5f52\u5c5e\u4e8e\u4e0a\u5e02\u516c\u53f8\u80a1\u4e1c\u7684\u51c0\u5229\u6da6"])
        return amount(find_row(pages[5], "\u5f52\u5c5e\u4e8e\u4e0a\u5e02\u516c\u53f8\u80a1\u4e1c\u7684\u51c0\u5229\u6da6(\u5143)", 3)[0])
    return None


def yearly(data, tag, earlier, reading):
    code, period = reading["issuer"], reading["period"]
    output = document(data, code, period, tag)
    require(output["complete"] and not any(output["conflict"]) and period.endswith("1231"), "Inconsistent annual")
    common = output["common"]
    values = {t[-1] for t in common}
    pages = [t[0] for t in common if t[1] == "statement"]
    special = [supplemental(x, code) for x in data["pages"].values()]
    require(len(set(special)) == 1, "Different code-specific readings")
    if special[0]:
        values.add(special[0])
    if code == "000056" and reading["day"] == "20120420":
        require(not pages and reading["native"] and earlier["pages"] == [4, 40], "Different four-column table")
    else:
        require(earlier["pages"][1] in pages, "Missing statement on the registered page")
    require(values == {earlier["amount"]} and earlier["basis"] == "paired_tables", "Annual amount changed")
    return dict(current=earlier["amount"], source=data["source"], proof=pin(output), pages=earlier["pages"],
                status=output["status"], table=pages, extra_identity=bool(special[0]), evidence=earlier["proof"])


def chosen(rows):
    selected = []
    for row in rows:
        for role, t in row["terms"].items():
            if t["match"] != "same" or t["last"] not in ACTIVE:
                continue
            require(all(v["match"] == "same" for v in row["terms"].values())
                    and t["added"] and len(t["series"]) == 2 and t["exact"] == t["series"][:1]
                    and t["days"][0] == t["publication"] < t["days"][1] < row["cutoff"],
                    "Different release history or impossible clock")
            selected.append(dict(code=row["code"], cutoff=row["cutoff"], normal=row["normal"],
                                 category=row["category"], period=t["period"], role=role,
                                 days=t["days"], last=t["last"], series=t["series"]))
    return selected


def confirm_notice(base, roots, control, refresh):
    require(control["held"][NOTICE][0] == LETTER and control["held"][NOTICE][2] == ["server"]
            and control["entries"][NOTICE][0][0] == "600671", "Different interim correction")
    data, tag = read_original(base, roots, NOTICE, LETTER, refresh=refresh)
    a, b = [notice(data["pages"][engine]) for engine in ("pdfium", "pypdf")]
    require(a == b and a[0]["amount"] != a[1]["amount"], "Interim correction did not reconcile")
    return dict(path=NOTICE, source=LETTER, text=tag, checks=a)


def evidence(base, cases, control, baseline, papers, *, refresh=False):
    paths = sorted({k for v in cases for k in v["series"]})
    require(len(paths) == 20 and pin(paths) == ALL and len(cases) == 52
            and len({(v["code"], v["cutoff"]) for v in cases}) == 52, "Wrong review cohort")
    roots = stores(base)
    letter = confirm_notice(base, roots, control, refresh)
    retained = load(base / FOLDER / "readings", READINGS["server"])["results"]
    reports = {}
    for path in paths:
        entry = baseline["documents"][path]
        receipt = retained[path]
        require(entry["proof"] == pin(receipt) and receipt["source"] == control["held"][path][0]
                and control["held"][path][2] == ["server"], "Different original source")
        data, proof = read_original(base, roots, path, receipt["source"], refresh=refresh)
        require(proof == receipt["text"], "Different native reading")
        if entry["period"].endswith("1231"):
            reports[path] = yearly(data, proof, papers[path], entry)
        else:
            require(entry["issuer"] == "600671" and entry["period"] == "20180930"
                    and entry["identity"] == "direct" and entry["physical"], "Unexpected nine-month position")
            i = ("20181030", "20190828").index(entry["day"])
            position = letter["checks"][i]
            tables = list(receipt["table"]["tables"].values())
            require(tables and all(t["width"] == 4 and t["mode"] == "interval" and t["page"] == (16, 18)[i]
                                   and t["printed"][0] == position["amount"] for t in tables),
                    "Unverified current year-to-date column")
            reports[path] = dict(current=position["amount"], source=data["source"], proof=pin(position),
                                 pages=[(16, 18)[i]], status=entry["identity"], table=position["pages"],
                                 extra_identity=False, evidence=pin(letter))
        require(entry["current"] in (None, reports[path]["current"]), "Conflict with original reading")
    return reports, letter


def totals(cases, reports):
    observed = Counter()
    for case in cases:
        left, right = [reports[k]["current"] for k in case["series"]]
        require(left and right and (left != right) == (case["last"] == "different"), "Changed revision effect")
        case["status"] = "confirmed_change" if left != right else "unchanged"
        observed[case["status"]] += 1
    return dict(cases=observed, changes=Counter(x["role"] for x in cases if x["status"] == "confirmed_change"),
                normal=sum(v["normal"] and v["status"] == "confirmed_change" for v in cases),
                issuers=len({x["code"] for x in cases}), reports=len(reports))


def report(base=DEFAULT, *, save=False, refresh=False):
    control = load(base / ROOT / "confirmed", CONFIRMED)
    baseline = load(base / FOLDER / "comparison", BASELINE)
    papers = earlier_register(base, control, baseline)
    cases = chosen(baseline["records"])
    reports, notice_ = evidence(base, cases, control, baseline, papers, refresh=refresh)
    summary = totals(cases, reports)
    output = dict(sources=[CONFIRMED, HISTORY, BASELINE, REGISTER, READINGS], prior=papers, reports=reports,
                  cases=cases, notice=notice_, summary=summary, **SAFETY)
    if save:
        persist(base / FOLDER / "revisions", output)
    return dict(proof=pin(output), prior=len(papers), **summary, **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT)
    cli.add_argument("--save", action="store_true")
    cli.add_argument("--refresh", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
