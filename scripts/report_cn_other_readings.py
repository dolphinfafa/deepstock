"""Read the original same-period report set on its capture hosts without selecting by amount."""
from __future__ import annotations

import argparse
from collections import Counter
import gc
import gzip
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory

from deepstock.data.store import digest
from scripts.cn_prior_text import VERSIONS, cached, encode_reading, extract
from scripts.cn_public_reports import resolve
from scripts.report_cn_other_sources import DEFAULT, DIGEST, SAFETY, SECURITY, load, persist, pin, require
from scripts.report_cn_sign_readings import inspect, stores

FOLDER = "cn-other-documents-20261228"
CONFIRMED = "edd76318659db2425f098aee872bf6b771b66887d8ce8533db2b696c29a7170d"
EARLIER = {
    "server": "8173b97c89443e082e6d470d362fcdfc27cf98c552a9edabeb7b099ee152fa76",
    "quantitative": "7a9b7406b7de57e113ee3fde3635132a9f9eb02a851ac08c64994de0927c6d2e",
}
PREVIOUS = ("texts", "annual", "comparative", "signs52", "advanced", "preceding")
MODE = "original-pair-1"
RESERVE = 12 * 2**30 + 2**26


def scrub(result):
    """Keep company comparisons exact without exporting page text."""
    result["name"] = pin(result["name"]) if result["name"] else None
    for row in result["table"]["tables"].values():
        for key in ("issuer", "title"):
            row[key] = pin(row[key]) if row[key] else None
        require(all(DIGEST.fullmatch(x) for x in row["printed"]), "Unhashed statement")
    require(all(all(not f or DIGEST.fullmatch(f) for f in cell[2:]) for cell in result["native"]),
            "Unhashed native values")
    return result


def read_one(area, paths, path, record, *, refresh=False):
    code, period, day, sha = record
    require(SECURITY.fullmatch(path) and path[10:20].replace("-", "") == day and period < day
            and len(code) == 6 and code.isdigit() and DIGEST.fullmatch(sha), "Changed public assignment")
    resolved = resolve(path, paths)
    require(resolved and resolved[1] == sha and digest(resolved[0]) == sha, "Wrong report receipt")
    file = resolved[0]
    prior = next((area / name for name in PREVIOUS if (area / name / (sha + ".json.gz")).is_file()), None)
    if prior:
        data, tag = cached(file, sha, prior, refresh=refresh)
    else:
        data = dict(extract(file), source=sha)
        packet, _ = encode_reading(data)
        tag = packet["proof"]
        require(pin(data) == tag and data["readers"] == VERSIONS, "Different new extraction")
    require(digest(file) == sha, "File changed during reading")
    if any(data["issues"].values()) or len(data["pages"]["pdfium"]) != len(data["pages"]["pypdf"]) or not data["pages"]["pdfium"]:
        return dict(complete=False, source=sha, text=tag, issues=data["issues"],
                    sizes={k: len(v) for k, v in data["pages"].items()})
    require(shutil.disk_usage(area).free >= RESERVE, "Insufficient temporary space")
    with TemporaryDirectory(dir=area, prefix="check-reports-") as temporary:
        result = inspect(data, tag, code, period, path, paths, Path(temporary))
    return dict(complete=True, **scrub(result))


def single(base, host, path, assignment, paths, *, save=False, refresh=False):
    area = base.parent / "takeover-20261224" / "filing-readers30"
    folder = base / FOLDER / "review" / host
    packet = dict(version=MODE, claim=assignment, file=path, host=host, **SAFETY)
    target = folder / (pin(packet) + ".json.gz")
    if target.is_file() and not refresh:
        cached_record = json.loads(gzip.decompress(target.read_bytes()))
        value = cached_record["record"]
        require(cached_record["request"] == packet and pin(value) == cached_record["proof"]
                and value["source"] == assignment[3], "Changed verified reading")
        current = resolve(path, paths)
        require(current and current[1] == value["source"], "Original file no longer agrees")
        return value
    value = read_one(area, paths, path, assignment, refresh=refresh)
    if save or target.is_file():
        saved = dict(request=packet, record=value, proof=pin(value))
        if not target.is_file():
            folder.mkdir(parents=True, exist_ok=True)
            raw = json.dumps(saved, sort_keys=True, ensure_ascii=True, separators=(",", ":")).encode()
            temp = target.with_suffix(".part")
            with temp.open("xb") as stream:
                stream.write(gzip.compress(raw, mtime=0))
            temp.replace(target)
        require(json.loads(gzip.decompress(target.read_bytes())) == saved, "Reading changed on repeat")
    return value


def audit(base, host, files, *, save=False, refresh=False, progress=False, shard=None, partitions=2):
    require(shard is None or (1 <= partitions <= 4 and 0 <= shard < partitions), "Invalid partition")
    paths = stores(base)
    selected = {k: v for k, v in sorted(files.items())
                if shard is None or int(v[3][:8], 16) % partitions == shard}
    out = {}
    for n, (path, entry) in enumerate(selected.items(), 1):
        if progress and (n == 1 or n % 10 == 0):
            print("reading", n, len(selected), path, flush=True)
        result = single(base, host, path, entry, paths, save=save, refresh=refresh)
        out[path] = result
        if progress and (n == 1 or n % 10 == 0 or n == len(selected)):
            summary = Counter(r.get("table", {}).get("status", "incomplete") for r in out.values())
            print("finished", n, sum(v.get("pages", 0) for v in out.values()), dict(summary), flush=True)
        if n % 10 == 0:
            gc.collect()
    return out


ACQUIRED = "5cba64372b3dbef07cc56d6b7693708d4dcc514b61c6be4a48791f11506e8124"
PUBLIC = "b556d6f88854dcd34346655076b709184d0eb53a9262d89e702d021474ddfdd2"
ADDITIONAL = "8f3d99399eabe89580c54364ab8a8e66dd7b2fe0dc3d3c3e4e872d919219a5e1"


def dispatch(base, *, save=False):
    """Recreate the two older inventories on the server. Retain original capture ownership."""
    control = load(base / "cn-other-directory-20261228" / "confirmed", CONFIRMED)
    require(pin(control["missing"]) == ADDITIONAL, "Changed new documents")
    held = control["held"]
    requests = {host: {} for host in EARLIER}
    for path, (code, period, day, size) in control["reports"].items():
        if path not in held:
            require(path in control["missing"], "No host assignment")
            continue
        sha, length, machines = held[path]
        require(len(machines) == 1 and machines[0] in EARLIER and length > 0 and DIGEST.fullmatch(sha)
                and path not in control["missing"], "Unconfirmed report ownership")
        requests[machines[0]][path] = [code, period, day, sha]
    for host, files in requests.items():
        packet = dict(host=host, source=CONFIRMED, files=files, **SAFETY)
        require(pin(packet) == EARLIER[host], "Earlier roster mismatch")
        if save:
            persist(base / FOLDER / "existing", packet)
    return dict(requests=EARLIER, registered={h: len(v) for h, v in requests.items()}, **SAFETY)


def roster(base, host):
    folder = base / FOLDER
    require(host in EARLIER, "Wrong report host")
    prior = load(folder / "existing", EARLIER[host])
    working = prior["files"].copy()
    require(prior["host"] == host and prior["source"] == CONFIRMED, "Wrong prior document request")
    if host == "quantitative":
        papers = json.loads((folder / "manifest.json").read_bytes())
        envelope = load(folder / "receipts", ACQUIRED)
        require(envelope["request"] == pin(papers) == PUBLIC and pin(papers["files"]) == ADDITIONAL
                and envelope["host"] == host and envelope["versions"].keys() == papers["files"].keys()
                and len(papers["files"]) == 288 and not working.keys() & papers["files"].keys(), "Missing public files")
        for path, (code, period, day, size) in papers["files"].items():
            if period.isdigit():
                require(period[4:] in ("0331", "0630", "0930", "1231") and len(period) == 8,
                        "Invalid fiscal type")
                working[path] = [code, period, day, envelope["versions"][path][0]]
    require(len(working) == len({row[3] for row in working.values()}) ==
            (1130 if host == "server" else 402), "Different number of full reports")
    return working


def report(base, host, *, save=False, progress=False, refresh=False, shard=None, partitions=2):
    if host == "dispatch":
        require(not refresh and shard is None, "Read options in dispatch")
        return dispatch(base, save=save)
    working = roster(base, host)
    results = audit(base, host, working, save=save, progress=progress,
                    refresh=refresh, shard=shard, partitions=partitions)
    complete = [x for x in results.values() if x["complete"]]
    summary = dict(files=len(results), pages=sum(d["pages"] for d in complete), complete=len(complete),
                   identities=Counter(d["status"] for d in complete),
                   tables=Counter(d["table"]["status"] for d in complete),
                   native=sum(any(v[2] for v in d["native"]) for d in complete))
    if shard is not None:
        return dict(shard=shard, **summary, **SAFETY)
    packet = dict(host=host, assignment=pin(working), input=CONFIRMED, versions=VERSIONS, results=results,
                  summary=summary, **SAFETY)
    if save:
        persist(base / FOLDER / "readings", packet)
    return dict(proof=pin(packet), **summary, **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("host", choices=["dispatch", *EARLIER])
    cli.add_argument("--base", type=Path, default=DEFAULT)
    cli.add_argument("--save", action="store_true")
    cli.add_argument("--progress", action="store_true")
    cli.add_argument("--refresh", action="store_true")
    cli.add_argument("--shard", type=int)
    cli.add_argument("--partitions", type=int, default=2)
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
