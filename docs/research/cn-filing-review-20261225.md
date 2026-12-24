# C1 filing coverage and historical identifiers

The [development audit](cn-monthly-coverage-20261225.md) remains blocked.
The [filing index](cn-filing-notices-20261225.csv) compares 49 public
observations in 47 documents against private issuer histories. This is
a selected retrospective check. All amounts concern consolidated income
attributable to the parent, year to date in CNY. No report was used to
change a timestamp, substitute a missing value or select a security.

## Two delistings and subsequent listings

The 71 issuer-months with no visible filing in the original histories
belong to two former listings. The Shanghai exchange gives both the end
of the original listing and the start of the later one in each notice.

| Former listing | First excluded day | Later listing | First day back | Old month-ends | Later code with complete components | Still incomplete |
| --- | --- | --- | --- | ---: | ---: | ---: |
| 600087.SH | 2014-06-05 | 601975.SH | [2019-01-08](https://www.sse.com.cn/disclosure/announcement/listing/c/c_20181227_4700819.shtml) | 30 | 26 | 4 |
| 601268.SH | 2015-05-21 | 601399.SH | [2020-06-08](https://www.sse.com.cn/disclosure/announcement/listing/c/c_20200529_5113769.shtml) | 41 | 41 | 0 |

Each original key returned four consolidated records, all published after
its delisting. In separate histories, the later keys returned 18 and 28
consolidated rows dated before their respective original delistings.
The eight overlapping period and publication keys agreed on the reported
amount. Name histories under the subsequent codes contained no earlier
listing interval. This is specific to the issuer statement lookup.

The comparison counts dates strictly before the old month-end and stops
at the original delisting. A complete set of components under the other
identifier establishes neither contemporaneous availability nor permission
to use it. Keep both exchange lifetimes separate, including the entire
gap in between. Do not add these pairs to the [continuous code changes](cn-monthly-identity-20261224.md)
or join prices, adjustment factors, status, trading or portfolio history.

### The missing comparative year

Checked 33 original annual and interim filings for these two issuers.
The later-key extracts matched 32 on both disclosure date and amount.
The exception explains why four cutoffs before April 2012 remain incomplete.

The [2010 annual report of 600087.SH, PDF page 4](https://static.cninfo.com.cn/finalpage/2011-03-04/59075470.PDF)
reported a profit in March 2011. The [2011 report, page 47](https://static.cninfo.com.cn/finalpage/2012-04-12/60817663.PDF)
shows a loss for 2010 in the comparative column. The extract matches
the subsequent amount and its April 2012 disclosure date. The earlier
publication proves there was an earlier statement. It cannot move the
later value back into 2011.

## Annual reports after one year of listing

The [month-end reconciliation](cn-monthly-input-review-20261224.md)
found 6,204 incomplete observations after a year of listing. Of these,
6,069 lacked the prior annual component, including 24 that also lacked
the prior matching interim. Repeated observations collapse to 695 distinct
issuer and fiscal-year pairs across 417 issuers. The 2019 annual period
for 600634.SH occurs in both timing groups, three times each. Its nominal
date of August 25, 2020 falls between those cutoffs and the actual date
is November 25. Count the pair once across all groups.

| Prior annual evidence at the cutoff | Observations | Distinct pairs | Issuers |
| --- | ---: | ---: | ---: |
| Absent through December 2020 | 1,346 | 135 | 78 |
| Actual date on or after the cutoff, no earlier nominal date | 110 | 64 | 64 |
| Actual date on or after the cutoff, earlier nominal date | 4,613 | 497 | 304 |

The same issuer can recur across rows. For each row, take the four pairs
with most affected cutoffs, breaking ties by code and year. This is a
diagnostic sample of 12 annual filings. It gives no population error rate.

- The first group had four public filings with no matching consolidated
  period in the development extract. For example, [600711.SH, page 91](https://static.cninfo.com.cn/finalpage/2019-03-28/1205949807.PDF)
  contains the 2018 result.
- In the second group, three originals matched in date and amount.
  [000022.SZ, page 6](https://static.cninfo.com.cn/finalpage/2018-03-07/1204455645.PDF)
  reported 2017 under its old code. The archive instead matched the
  restated 2017 column in the [2018 report, page 128](https://static.cninfo.com.cn/finalpage/2019-03-30/1205967798.PDF)
  under 001872.SZ. The 2018 current-year figure also matched.
- In the last group, the archived period matched one original amount at a
  different date. The other three differed in both date and amount.
  For 002181.SZ, the [April 2015 report, page 8](https://static.cninfo.com.cn/finalpage/2015-04-08/1200796316.PDF)
  shows a profit for 2014. The [April 2017 update, page 9](https://static.cninfo.com.cn/finalpage/2017-04-19/1203323104.PDF)
  shows a loss. The private history matches the update.

Across the 12 selected originals, four lack a period in the development
extract, four differ on both date and amount, one matches the amount
only and three match both. The remaining four checks in the index are
two comparative columns, the updated 2014 report and the current figure
in the 2018 report. All four match. A missing original, a later revision
and an unavailable period require different treatment.

## Other unresolved histories

The eleven same-date conflicts across ten issuers were all dated before
the corresponding listing. Six month-end conflicts involved three issuers
under a year old. The four empty responses belonged to companies that
delisted before the first cutoff. The three rejected histories contained
pre-listing August or May endpoints. These facts help prioritize review.
The admission rule still requires evidence for the complete scope.

## Reproduction

Run `conda run -n deepstock python -m scripts.report_cn_filing_checks` on
the private input host. This reads the pinned reference files and all
development income histories. The separate filing table records publication dates
from the disclosure index, source URLs, one-based PDF page numbers, file
digests and a check value for each amount. To verify a check value, read
the reported year-to-date figure in yuan, convert exactly to signed
integer fen and hash the ASCII digits with a minus sign only for negative
values and no trailing newline. Use the specified prior-year column for
comparatives. No provider value or filing body is distributed.

The issuer version-set SHA-256 is
`bc4564809e9a6cb2510bc58510768c33ff2cc6705d17ae0f8de157fc2908361f`.
The LF-normalized filing table SHA-256 is
`d2f4ed44f388794c614790b176085add475237c2d638d3efec89dfc060740223`.
The comparison has no writer, network client or strategy output. Its
results leave every admission blocker and both holdouts unchanged.
