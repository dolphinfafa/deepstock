"""Keep four issuer allocation observations separate from circulation and market data."""
from __future__ import annotations

import argparse
from decimal import Decimal
import json
from pathlib import Path
import re

from scripts.cn_paired_share_readings import (
    DEFAULT, ENGINES, INDEX, PUBLICATIONS, ROOT, SAFETY, assignments, load, local, norm, persist, pin, require, stores,
)


BUCKET = 100000
CASES = {
    "002357": ("20130715", "case"),
    "002358": ("20130715", "peer"),
    "601126": ("20201023", "case"),
    "601127": ("20201023", "peer"),
}
SELECTED = {
    "62391405": ("002357", "20130420", [1]),
    "62589871": ("002358", "20130618", [1]),
    "62616045": ("002357", "20130627", [1]),
    "1207992307": ("601126", "20200702", [1]),
    "1208036495": ("601127", "20200716", [1]),
    "1208274591": ("601126", "20200828", [30, 51]),
}
QTY = r"([1-9][0-9]{0,2}(?:,[0-9]{3})+|[1-9][0-9]{3,})"
ORIGINAL = re.compile(r"\u4ee5\u516c\u53f8\u73b0\u6709\u603b\u80a1\u672c" + QTY + r"\u80a1\u4e3a\u57fa\u6570")
LESS = re.compile(r"\u516c\u53f8\u4ee52019\u5e74\u672b\u603b\u80a1\u672c" + QTY + r"\u80a1\u6263\u51cf\u4e0d\u53c2\u4e0e\u5229\u6da6\u5206\u914d\u7684\u56de\u8d2d\u80a1\u4efd" + QTY + r"\u80a1,\u5373" + QTY + r"\u80a1\u4e3a\u57fa\u6570")
INITIAL = re.compile(r"\u4ee5\u65b9\u6848\u5b9e\u65bd\u524d\u7684\u516c\u53f8\u603b\u80a1\u672c" + QTY + r"\u80a1\u4e3a\u57fa\u6570")
CUSTODY = re.compile(r"\u516c\u53f8\u56de\u8d2d\u4e13\u7528\u8bc1\u5238\u8d26\u6237" + QTY + r"\u4eba\u6c11\u5e01\u666e\u901a\u80a1" + QTY)
FACE = re.compile(r"\u4eba\u6c11\u5e01\u666e\u901a\u80a1\(A\u80a1\).{1,22}\u80a1\(\u6bcf\u80a1\u9762\u503c1(?:\.0{1,2})?\u5143")
CAPITAL = re.compile(r"\u516c\u53f8\u6ce8\u518c\u8d44\u672c\u4e3a([0-9][\d,.]*)\u4e07\u5143")
BUSINESS = re.compile(r"\u6ce8\u518c\u8d44\u672c:\(\u4eba\u6c11\u5e01\)([\u58f9\u8d30\u53c1\u8086\u4f0d\u9646\u67d2\u634c\u7396\u96f6\u62fe\u4f70\u4edf\u4e07\u4ebf]+)\u5143")
OBSERVED = "dad5312637e5172ed67bf047daa49c383ca11201811388e123bb3469a1d8bfc9"


def one(expression, page):
    results = list(expression.finditer(page))
    require(len(results) == 1, "Missing or ambiguous public share phrase")
    return results[0].groups()


def quantities(expression, page):
    return [int(v.replace(",", "")) for v in one(expression, page)]


def distribution(page):
    total, excluded, payable = quantities(LESS, page)
    require(total == excluded + payable and 0 < excluded < total
            and "\u672c\u6b21\u5229\u6da6\u5206\u914d\u4e0d\u8fdb\u884c\u8d44\u672c\u516c\u79ef\u8f6c\u589e\u80a1\u672c\u548c\u9001\u7ea2\u80a1" in page, "Different allocation or share change")
    return dict(prior_total=total, excluded=excluded, payable=payable)


def custody(page, history):
    one(FACE, history)
    original, domestic = quantities(CUSTODY, page)
    require(original == domestic, "Different account and domestic-line counts")
    registered, = one(CAPITAL, history)
    require(re.fullmatch(r"(?:[0-9]{1,3}(?:,[0-9]{3})+|\d+)(?:\.\d{1,4})?", registered), "Ambiguous capital units")
    value = Decimal(registered.replace(",", "")) * 10000
    require(value.is_finite() and value == int(value) and value > original, "Invalid registered capital")
    # Retain a currency cross-check only. Face value on an earlier issue cannot establish today's quantity.
    return original, int(value), len(registered.partition(".")[2])


def read(code, number, texts):
    current = texts[0]
    if number in ("62391405", "62589871", "1208036495"):
        amount, = quantities(INITIAL if number == "1208036495" else ORIGINAL, current)
        require("\u80a1\u6743\u767b\u8bb0\u65e5" in current and "\u73b0\u91d1" in current, "Missing distribution context")
        return {"before_plan" if number == "1208036495" else "current_base": amount}
    if number == "1207992307":
        return distribution(current)
    if number == "62616045":
        require(code == "002357" and all(w in current for w in ("\u5b50\u516c\u53f8", "\u53c2\u80a1", "\u5de5\u5546\u6ce8\u518c\u767b\u8bb0", "\u7ecf\u8425\u8303\u56f4")),
                "Unconfirmed registration subject")
        one(BUSINESS, current)
        return {}
    require(number == "1208274591" and code == "601126" and len(texts) == 2, "Unrecognized public record")
    original, _, _ = custody(*texts)
    return {"account": original}


def checked_pages(data, code, numbers):
    pages = [data["pages"][k] for k in ENGINES]
    require(not any(data["issues"].values()) and len(pages[0]) == len(pages[1]) >= max(numbers)
            and all(re.search(r"(?<![0-9])" + code + r"(?![0-9])", norm(seq[0])) for seq in pages),
            "Different document code, count or native reader failure")
    first, second = [[norm(seq[n-1]) for n in numbers] for seq in pages]
    require(first == second and all(first), "Different printed page")
    return first


def reference(code, day, label, amount):
    require(type(amount) is int and amount > 0 and label and code in CASES
            and day == CASES[code][0], "Unknown date or invalid public quantity")
    key = [PUBLICATIONS, code, day, label]
    return [pin([*key, "exact", amount]), pin([*key, BUCKET, amount // BUCKET])]


def audit(base):
    host = "quantitative"
    packet = load(base / ROOT / "indices", INDEX[host])
    ledger = assignments(base, host)
    docs = load(base / ROOT / "titles", PUBLICATIONS)["documents"]
    require(packet["ledger"] == pin(ledger) and packet["records"].keys() == ledger.keys(), "Unconfirmed local evidence")
    roots, views, records = stores(base), {}, {}
    capital = {}
    numbers = {c: {} for c in CASES}
    for p, doc in sorted(docs.items()):
        code = doc["code"]
        if code not in CASES:
            continue
        key = Path(p).stem
        target, _ = CASES[code]
        require(p in ledger and doc["day"] <= target and key not in views, "Issuer-day or receipt mismatch")
        views[key] = [code, pin(doc)]
        if key not in SELECTED:
            continue
        c, day, pages = SELECTED[key]
        require((code, doc["day"]) == (c, day) and day < target and p[10:20].replace("-", "") == day,
                "Wrong public clock")
        data, proof = local(base, p, ledger[p], roots)
        original = packet["records"][p]
        require(proof == original["text"] and original["source"] == data["source"] and original["clean"],
                "Different native report")
        texts = checked_pages(data, code, pages)
        values = read(code, key, texts)
        require(not numbers[code].keys() & values.keys(), "Conflicting assigned readings")
        numbers[code].update(values)
        records[key] = dict(issuer=code, day=day, pages=pages, proof=proof, lines=pin(texts),
                            fields=sorted(values), source=data["source"])
        if key == "1208274591":
            _, amount, precision = custody(*texts)
            capital = dict(precision=precision, equals_prior_at_face_one=amount == numbers[code]["prior_total"])
    require(records.keys() == SELECTED.keys() and all(numbers.values()) and capital, "Missing assigned disclosures")
    repurchase = numbers["601126"]["excluded"] == numbers["601126"]["account"]
    digests = {c: {role: reference(c, CASES[c][0], role, value) for role, value in values.items()}
               for c, values in numbers.items()}
    return dict(host=host, source=INDEX[host], evidence=records, directory=pin(views), reviewed=len(views),
                registered=capital, repurchase=repurchase, claims=digests, **SAFETY)


def report(base=DEFAULT.parent, *, save=False):
    result = audit(base)
    require(pin(result) == OBSERVED, "Changed distribution evidence")
    if save:
        persist(base / ROOT / "distribution", result)
    return dict(proof=OBSERVED, holdings=result["repurchase"], capital=result["registered"],
                publications=result["reviewed"], **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
