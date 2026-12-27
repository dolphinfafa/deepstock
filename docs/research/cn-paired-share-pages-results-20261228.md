# Share movement pages in the paired public record

December 28, 2026 in China. The [native page readings](cn-paired-share-readings-results-20261228.md)
locate movement candidates in 45 documents for **22 of 56**
issuers. Including the opening and closing period layout
gives 24 issuers. These are page locations for examination.
A holder list or boilerplate can contain the very same
terms. No inferred share values or implied stability.

## Finding the relevant tables

The [location protocol](cn-paired-share-tables-plan-20261228.md)
checks each term on the same physical page under both
readers. Require a before and after expression or opening
and closing terms, at least one quantity, proportion,
structure or change term, plus unrestricted and total
language and either a restricted or domestic reference
on that page or within the next two. Preserve all possible
locations. Separate rows for the 63 unmarked full periodic
reports and the other 386, which include four nonstandard
titles and all earlier server notices.

| Wording hint, files | Standard full | Other |
| --- | ---: | ---: |
| Before and after | 18 | 27 |
| Beginning and end | 12 | 1 |
| Restricted and unrestricted with structure or total | 36 | 45 |
| Unrestricted and total on one page | 41 | 65 |
| Possible statement of no change | 31 | 2 |
| Distribution and base reference | 11 | 59 |
| Possible action implementation | 18 | 69 |
| Earlier issue at unit face value | 24 | 32 |

The rows overlap. Among the 56 represented by an earlier
standard full report, 18 issuers have a movement candidate
in such a report and 30 have a possible statement of stable
capital. The union has 47. Future conversions, changes
after a period, subsidiary accounts, restricted blocks
and different classes all require separate checks.

## Physical coordinates

Keep every movement and opening-to-closing candidate, every
class table and each same-page match. Include a page on
either side, bounded by the document. Both readers yield
coordinates on 459 of 461 pages in 113 files. The two empty
pages are page four of 1208093933 and page five of 1208429697.
They immediately follow candidate regions. Preserve both
in the [single-engine image check](cn-paired-share-scans-plan-20261228.md).
No OCR result can replace a native reading.

Verify the [page terms](../../scripts/cn_paired_share_pages.py)
and [positions](../../scripts/cn_paired_share_grid.py) in
Conda deepstock. The first two commands run on the archive
server and the last three on the quantitative computer.
Reuse the original local reader modules. Do not copy page
content across hosts.

```bash
python -B -m scripts.cn_paired_share_pages server --save
python -B -m scripts.cn_paired_share_grid server --save
python -B -m scripts.cn_paired_share_pages initial --save
python -B -m scripts.cn_paired_share_pages quantitative --save
python -B -m scripts.cn_paired_share_grid quantitative --save
```

| Evidence | SHA-256 |
| --- | --- |
| Server page locations | `f49040ff04727dc06762852e6bd8f1634e192d71586da0de1435668e17ca26a3` |
| Initial 20 locations | `1b152afdd4c1fd0d70e88211bcb63eac31631cdb013f86d217f20627430fd2c3` |
| Complete quantitative locations | `aaf3d4ee644ab8ac2b0a20fa242f510748d584d30e96c5bcedcd9b3b5defaaad` |
| Server coordinates, 15 pages | `ff83d67bb99e8d27095c2eb1982c4cb36f1c97d2a03c2310475efe5a01242287` |
| Quantitative coordinates, 446 pages | `f5dc09a5387d1426c37abfec352177fe87affb66c8d35f5d985e9c2e50779a03` |

No price, volume, daily vendor count, turnover or outcome
was used to choose page regions. Both admissions and all
strategy gates remain unchanged.
