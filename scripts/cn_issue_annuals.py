"""Double-check the annual column and the four printed quarters without a reference amount."""
from __future__ import annotations

import gc
import gzip
import json
import shutil

from deepstock.data.store import digest
from scripts.cn_advanced_fields import positions
from scripts.cn_prior_annual_fields import document
from scripts.cn_prior_text import VERSIONS, cached, encode_reading, extract
from scripts.cn_public_reports import resolve
from scripts.report_cn_other_readings import DIGEST, PREVIOUS, RESERVE, SAFETY, SECURITY, pin, require, stores

AREA = "cn-original-issues-20261228"
MODE = "printed-annual-1"


def validate(path, assignment):
    code, period, issued, version = assignment
    require(SECURITY.fullmatch(path) and path[10:20].replace("-", "") == issued and issued < "20201130"
            and len(code) == 6 and code.isdigit() and len(period) == 8 and period.isdigit() and period.endswith("1231")
            and period < issued and DIGEST.fullmatch(version), "Unverified annual publication")


def evidence(item):
    """Keep changed quarterly arithmetic as a warning even if the annual cell agrees."""
    require(item["period"].endswith("1231") and DIGEST.fullmatch(item["source"])
            and DIGEST.fullmatch(item["proof"]), "Wrong annual reading")
    field = positions(item)
    quarter = {q[-1] for q in item["quarters"]}
    require(all(DIGEST.fullmatch(x) for x in quarter) and
            item["checked_sum"] == bool(quarter and item["common"] and not item["competing"]
                                         and not any(item["conflict"]))
            and item["balanced"] == (item["checked_sum"] and quarter == {r[-1] for r in item["common"]}),
            "Displaced quarterly sum")
    return dict(field=field, status=item["status"], name=pin(item["name"]) if item["name"] else None,
                pages=item["pages"], complete=item["complete"], source=item["source"], text=item["proof"],
                extraction=pin(item), compared=item["checked_sum"], balanced=item["balanced"],
                competing=item["competing"], quarters=item["quarters"])


def read(base, file, assignment):
    code, period, _, version = assignment
    area = base.parent / "takeover-20261224" / "filing-readers30"
    prior = next((area / n for n in PREVIOUS if (area / n / (version + ".json.gz")).is_file()), None)
    if prior:
        data, proof = cached(file, version, prior)
    else:
        data = dict(extract(file), source=version)
        record, _ = encode_reading(data)
        proof = record["proof"]
    require(digest(file) == version and pin(data) == proof and data["readers"] == VERSIONS,
            "Different annual text or source")
    return evidence(document(data, code, period, proof))


def single(base, paths, path, assignment, *, save=False, refresh=False):
    validate(path, assignment)
    request = dict(file=path, assignment=assignment, versions=VERSIONS, mode=MODE, **SAFETY)
    target = base / AREA / "annual" / (pin(request) + ".json.gz")
    item = resolve(path, paths)
    require(item and item[1] == assignment[3] == digest(item[0]), "Different annual report")
    if target.exists():
        record = json.loads(gzip.decompress(target.read_bytes()))
        result = record["evidence"]
        require(record["request"] == request and record["proof"] == pin(result)
                and result["source"] == assignment[3], "Corrupted annual receipt")
        if refresh:
            require(result == read(base, item[0], assignment), "Annual reading did not reproduce")
        return result
    require(shutil.disk_usage(base).free >= RESERVE, "Insufficient space for annual evidence")
    result = read(base, item[0], assignment)
    if save:
        target.parent.mkdir(parents=True, exist_ok=True)
        record = dict(request=request, evidence=result, proof=pin(result))
        tmp = target.with_suffix(".part")
        with tmp.open("xb") as out:
            out.write(gzip.compress(json.dumps(record, ensure_ascii=True, sort_keys=True).encode(), mtime=0))
        tmp.replace(target)
        require(json.loads(gzip.decompress(target.read_bytes())) == record, "Different annual receipt")
    return result


def annuals(base, files, *, save=False, progress=False, refresh=False):
    paths = stores(base)
    selected = {p: s for p, s in sorted(files.items()) if s[1].endswith("1231")}
    require(len(selected) == 148, "Unexpected annual sample")
    result = {}
    for i, (p, s) in enumerate(selected.items(), 1):
        result[p] = single(base, paths, p, s, save=save, refresh=refresh)
        if i % 10 == 0:
            gc.collect()
        if progress and (i == 1 or i % 10 == 0 or i == len(selected)):
            print("annual", i, len(selected), sum(x["pages"] for x in result.values()), flush=True)
    return result
