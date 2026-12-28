"""H7 development-only source projection. Keep all underlying evidence on the quantitative host."""
import csv
import gzip
import io
import json
from collections import defaultdict
from datetime import datetime
from hashlib import sha256
from zipfile import ZipFile

from deepstock.data.store import DataStore
from deepstock.strategies.us.sec_events import history
from scripts.capture_h7_quarters import HISTORY, QUARTERS, ROOT, verify
from scripts.report_sec_notice_calendar import receipt
from scripts.report_sec_periodic_other_issuers import membership_inputs


def preserve(key, data):
    payload = json.dumps(data, separators=(",", ":"), sort_keys=True).encode()
    path = ROOT / (key + ".json.gz")
    if path.exists():
        if gzip.decompress(path.read_bytes()) != payload:
            raise ValueError("Changed " + key)
    else:
        with path.open("xb") as fp:
            fp.write(gzip.compress(payload, compresslevel=2, mtime=0))
    print(key, len(data), sha256(payload).hexdigest(), flush=True)


def clocks():
    table, members, meta = membership_inputs()
    intervals = defaultdict(list)
    for r in table[table.status == "matched"].itertuples():
        for span in members.get(r.symbol, []):
            lo = max("2014-10-01", str(r.valid_from), span["start"])
            hi = min("2024-12-31", str(r.valid_to), span["end"])
            if lo <= hi:
                intervals[str(r.cik)].append([lo, hi, r.symbol])
    preserve("intervals", intervals)
    store = DataStore()
    captures, times = [], {}
    for cik in sorted(intervals):
        path = HISTORY / "submissions" / (cik + ".json")
        if not path.exists():
            continue
        info = json.loads(path.read_bytes())
        pages = [None] + info["pages"]
        for v, page in zip(info["capture_versions"], pages, strict=True):
            url = history.submissions_page_url(page) if page else history.submissions_url(int(cik))
            data, _ = receipt(store, v, url, "submissions-page" if page else "submissions")
            captures.append(v)
            if not page:
                if int(data["cik"]) != int(cik):
                    raise ValueError("Wrong filing issuer")
                data = data["filings"]["recent"]
            for d, form, acc, stamp in zip(*(data[k] for k in (
                    "filingDate", "form", "accessionNumber", "acceptanceDateTime")), strict=True):
                if "2014-10-01" <= d <= "2024-12-31" and form in ("4", "4/A"):
                    rec = [cik, d, form, stamp]
                    if times.setdefault(cik + ':' + acc, rec) != rec:
                        raise ValueError("Conflicting acceptance record")
    preserve("clocks", times)
    preserve("captures", captures)


def day(value):
    return datetime.strptime(value, "%d-%b-%Y").date().isoformat()


def purchases():
    issuers = set(json.loads(gzip.decompress((ROOT / "intervals.json.gz").read_bytes())))
    for quarter in QUARTERS:
        proof = verify(quarter)
        with ZipFile(ROOT / (quarter + "_form345.zip")) as z:
            def rows(name):
                f = next(f for f in z.namelist() if f.upper() == name+".TSV")
                with io.TextIOWrapper(z.open(f), encoding="utf-8-sig", errors="replace") as fp:
                    yield from csv.DictReader(fp, delimiter="\t", quoting=csv.QUOTE_NONE)
            forms = {}
            for r in rows("SUBMISSION"):
                if r["DOCUMENT_TYPE"] in ("4", "4/A") and r["ISSUERCIK"].lstrip("0") in issuers:
                    filed = day(r["FILING_DATE"])
                    if "2014-10-01" <= filed <= "2024-12-31":
                        forms[r["ACCESSION_NUMBER"]] = dict(cik=r["ISSUERCIK"].lstrip("0"), filed=filed,
                            form=r["DOCUMENT_TYPE"], owners=[], tx=[], notes=[r["REMARKS"] or ""], source=proof)
            for r in rows("NONDERIV_TRANS"):
                acc = r["ACCESSION_NUMBER"]
                if acc in forms and r["TRANS_CODE"] == "P" and r["TRANS_ACQUIRED_DISP_CD"] == "A" and (
                        r["EQUITY_SWAP_INVOLVED"] == "0" and r["TRANS_DATE"]):
                    forms[acc]["tx"].append([day(r["TRANS_DATE"]), r["SECURITY_TITLE"], r["TRANS_SHARES"],
                                              r["TRANS_PRICEPERSHARE"], r["DIRECT_INDIRECT_OWNERSHIP"]])
            forms = {k:v for k,v in forms.items() if v["tx"]}
            for r in rows("REPORTINGOWNER"):
                if r["ACCESSION_NUMBER"] in forms:
                    forms[r["ACCESSION_NUMBER"]]["owners"].append([r["RPTOWNERCIK"], r["RPTOWNER_RELATIONSHIP"]])
            for r in rows("FOOTNOTES"):
                if r["ACCESSION_NUMBER"] in forms:
                    forms[r["ACCESSION_NUMBER"]]["notes"].append(r["FOOTNOTE_TXT"] or "")
            preserve(quarter, forms)


if __name__ == "__main__":
    clocks()
    purchases()
