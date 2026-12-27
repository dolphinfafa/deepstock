# Prior reported share classes on the four original issuers

December 28, 2026 in China. **Eight of twelve** earlier
annual and interim reports pass the complete table checks.
Each of those eight has an exact match for closing issued,
restricted and unrestricted shares in the existing daily
archive. Only the 2019 annual for 601126 matches all three
at its paired daily target. A historical match alone gives
no date for the arrival of a provider update.

## Preserve the printed record

Use the [reported balance plan](cn-paired-share-reported-plan-20261228.md)
on the existing [public directories](cn-paired-share-earlier-results-20261228.md).
Include the separate 2020 repurchase completion for 601126.
The 13 documents contain 18 relevant pages and five split
tables. Both native readings place identical text in every
cell on 195 of 217 rows. Retain the other 22 including
headers and reader disagreements.

- Reconcile the tables after isolating the printed edges
  intersecting the relevant rows. Require matching column
  locations on continuation pages. Ten fiscal tables read
  directly. On [601126 H1 page 25](https://static.cninfo.com.cn/finalpage/2019-08-30/1206727453.PDF#page=25)
  the domestic ordinary label spans pages. The first row
  on page 26 is empty and the following row has only the
  last character of the label. Both readers agree. Joining
  the label leaves the digits on their original row.
- Eleven have paired class amounts that sum to both issued
  totals. Ten pass the additional endpoint checks. Require
  an original release with verified issuer, period and
  share unit as well. The 002358 interim lacks the explicit
  unit at the selected table. The later 601127 H1 version
  repeats the exact earlier table. Preserve its different
  disclosure date.
- In [002357 H1 page 8](https://static.cninfo.com.cn/finalpage/2012-08-03/61364443.PDF#page=8)
  one reader joins amounts in the wrong cell. Equal digits
  after removing all cell boundaries cannot recover the
  independent columns. Leave this table unread. The
  [2012 annual](https://static.cninfo.com.cn/finalpage/2013-03-09/62196740.PDF#page=45)
  has identical share readings to the subsequent
  [revision](cn-paired-share-columns-results-20261228.md).
  Both preserve the discrepant opening restricted percentage.
  The printed closing amounts equal the prior classes
  in the [February release](cn-paired-share-releases-results-20261228.md).
  They cannot reverse the effective February 18 change.

## Archive matches

The [calendar](cn-paired-share-calendar-results-20261228.md)
has 1,610 issuer-days. Use the original date, previous
and following observations around each public boundary.
Missing records interrupt the count. The dates below
are first and last **observed closing-class matches**.
Multiple runs are preserved. An opening balance uses
a separate comparison.

| Security | Publication | Period | First | Last | Days | Runs | Full checks |
| --- | --- | --- | --- | --- | ---: | ---: | --- |
| 002357 | 2012-04-23 | 2011 FY | 2012-01-04 | 2012-08-02 | 138 | 4 | Yes |
| 002357 | 2012-08-03 | 2012 H1 | Unread | Unread | - | - | No |
| 002357 | 2013-03-09 | 2012 FY | None | None | 0 | 0 | No |
| 002358 | 2012-02-28 | 2011 FY | 2012-01-04 | 2012-05-15 | 82 | 4 | Yes |
| 002358 | 2012-08-10 | 2012 H1 | 2012-05-23 | 2013-02-08 | 177 | 3 | No |
| 601126 | 2019-03-29 | 2018 FY | 2019-03-29 | 2019-06-20 | 55 | 1 | Yes |
| 601126 | 2019-08-30 | 2019 H1 | 2019-06-21 | 2020-03-26 | 187 | 1 | Yes |
| 601126 | 2020-03-27 | 2019 FY | 2020-03-27 | 2020-10-23 | 139 | 1 | Yes |
| 601127 | 2019-03-26 | 2018 FY | 2019-01-03 | 2019-04-02 | 59 | 1 | Yes |
| 601127 | 2019-08-13 | 2019 H1 | 2019-06-17 | 2019-10-08 | 76 | 1 | Yes |
| 601127 | 2019-10-31 | 2019 H1 | 2019-06-17 | 2019-10-08 | 76 | 1 | No |
| 601127 | 2020-04-28 | 2019 FY | 2020-01-03 | 2020-04-02 | 58 | 2 | Yes |

## Reproduction on the quantitative computer

In Conda deepstock with the pinned PDF libraries use
[physical borders](../../scripts/cn_paired_fiscal_borders.py)
followed by [fiscal quantities](../../scripts/cn_paired_fiscal_counts.py).
Use only local evidence. See the
[separate announcement and server comparison](cn-paired-share-repurchase-results-20261228.md).

```bash
python -B -m scripts.cn_paired_fiscal_borders --save
python -B -m scripts.cn_paired_fiscal_counts --save
```

- Border SHA-256 `fd0788b4b77235176fcbae82fe7d310af506100bef64d4d8cfc7e60b9ae38abf`.
- Fiscal SHA-256 `9fbde4f38501d49c18798a8bf13b17f489db7c7b729a5140652ba1e2b07efe43`.

Both C1 admissions remain blocked. No substitution, rank,
investment action or sealed sample access.
