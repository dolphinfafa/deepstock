# Other evidence on the eight missing component dates

December 27, 2026. Of the 14 issuer months where one component
lacks a [same-day full report](cn-advanced-columns-results-20261227.md),
**11 have a signed match on that date in another type of document.**
Every one of the other required terms in these 11 months passed
the original screen. Two have an explanation only, one has
conflicting amounts. Leave all 14 outside the original periodic
result. Keep the 37 absent annual components separate.

## Disclosure on the requested date

The [fixed scope](cn-advanced-notices-plan-20261227.md) includes
13 separate documents, one later comparative and three
thousand-yuan filings. Use the original 2,220 receipts only.
The same accounting result can be printed in different contexts.
Use two native readers, independent column locations where noted
and the dated signed digest on the development server. A day is
usable for this audit only when strictly before the specified
cutoff. It is never proof of historical vendor delivery.

| Issuer and publication | Uses | Result |
| --- | ---: | --- |
| [000755, November 21, 2017](https://static.cninfo.com.cn/finalpage/2017-11-21/1204154065.PDF#page=2) | 1 | The notice describes a revenue and cost correction with no impact on net income. No newly reported parent amount. |
| [002450, July 18, 2019](https://static.cninfo.com.cn/finalpage/2019-07-18/1206457842.PDF#page=1) | 1 | Finance expense, interest expense and interest income are corrected. The rest is stated unchanged. No new signed parent row. |
| [002575, June 23, 2020](https://static.cninfo.com.cn/finalpage/2020-06-23/1207951249.PDF#page=3) | 4 | Two half-year and two nine-month uses. The before, after and adjustment columns reconcile. |
| [002629, September 16, 2020](https://static.cninfo.com.cn/finalpage/2020-09-16/1208444767.PDF#page=6) | 2 | The auditor's 2019 consolidated correction and the issuer numbers agree. Preserve the different headings. |
| [002848, January 16, 2017](https://static.cninfo.com.cn/finalpage/2017-01-16/1203017880.PDF#page=24) | 1 | Two printed copies agree with each other and differ from the stored amount. See the conflicting scan below. |
| [601901, August 9, 2011](https://static.cninfo.com.cn/finalpage/2011-08-09/59790400.PDF#page=13) | 3 | The listing notice gives the matching unaudited half-year result and states that no separate half-year report will follow. |
| [603042, April 26, 2018](https://static.cninfo.com.cn/finalpage/2018-04-26/1204788226.PDF#page=13) | 2 | The prior-year column of the 2018 first-quarter statement agrees. It establishes the comparative in 2018 only. |

The earlier same-period native readings match the unchanged value
in the two scope-only cases. This cannot substitute for a new
signed amount. The six uses of dated corrections have different
earlier figures. Fourteen uses represent eight distinct dates
by issuer and period, including the two 002575 periods.

## Accounting checks

- The [002575 correction](https://static.cninfo.com.cn/finalpage/2020-06-23/1207951249.PDF#page=7)
  on pages 3, 6 and 7 is independently repeated in the
  [corrected statements](https://static.cninfo.com.cn/finalpage/2020-06-23/1207951257.PDF#page=42)
  on pages 9, 37 and 42. Before plus adjustment equals after for
  all three periods. Half-year plus the third quarter equals the
  cumulative nine months in every before, after and change column
  and both years of the corrected statements. Nine earlier
  company months retain their older figures.
- The [002629 announcement](https://static.cninfo.com.cn/finalpage/2020-09-16/1208444764.PDF#page=3)
  has a company heading for the 2019 row. The
  [auditor attachment](https://static.cninfo.com.cn/finalpage/2020-09-16/1208444767.PDF#page=5)
  explicitly labels the consolidated table on pages 5 and 6.
  Distinguish it from the preceding 2018 table. Both readers
  identify the physical column order in both files, including
  the change heading on a separate line. All three signed columns
  agree between files and the arithmetic balances. Use only the
  explicitly consolidated heading for the dated comparison.
  Five earlier uses match the original and two the correction.

## Conflicting sources and lower precision

For 002848 the [offering summary](https://static.cninfo.com.cn/finalpage/2017-01-16/1203017880.PDF#page=336)
reports reviewed, unaudited results on pages 24 and 335-336.
Both native readers agree on both years. Neither the separate
review nor the audit attachment had extractable native text.
A subsequent [quarterly comparative](https://static.cninfo.com.cn/finalpage/2017-10-27/1204079547.PDF#page=20)
on a currently cancelled title supplies a third different amount.
Neither it nor the public summary is the stored figure.

The [scanned review](https://static.cninfo.com.cn/finalpage/2017-01-16/1203017866.PDF#page=6)
was examined after noticing the disagreement. The [local OCR
check](../../scripts/report_cn_advanced_scan.py) on the collecting
computer preserves ten full renderings and 12 header-strip
readings by digest. The four physical columns distinguish
July-September from January-September in two successive years.
The third column has a readable 2016 cumulative label on four
strips across two rendering scales. The full parent concept
is recognizable in all ten. Seven renderings give an exact,
unrepaired amount in that column. All seven match the private
record. Three remain unreadable. The same OCR engine and image
are repeated here. This is one conflicting document, not seven
independent confirmations. No OCR amount entered the native
evidence or the historical calculations.

For 000063 the three [earlier unit checks](cn-prior-residuals-results-20261227.md)
use pages [26](https://static.cninfo.com.cn/finalpage/2017-04-18/1203313044.PDF#page=26),
[135](https://static.cninfo.com.cn/finalpage/2018-03-16/1204480445.PDF#page=135)
and [27](https://static.cninfo.com.cn/finalpage/2018-04-28/1204826927.PDF#page=27).
Both years reconcile the ordinary allocation, perpetual holders
and minority amounts with total income. All six uses in two
months match the ordinary allocation alone in thousands of yuan.
One title bears a cancellation marker. No full-precision promotion.

## Two other notices

The [600580 notice](https://static.cninfo.com.cn/finalpage/2011-04-09/59242907.PDF#page=1)
identifies fiscal 2010 and corrects shareholder and litigation
information. Both annual readings on pages 6 and 72 agree
across the two versions. For [002639](https://static.cninfo.com.cn/finalpage/2016-01-19/1201924525.PDF#page=4)
the cumulative parent amounts before and after agree with the
original and revised reports respectively. The single quarter
on page 3 does not supply this comparison. The notice lacks
its own verified currency heading and remains a control only.

## Reproduction

Use deepstock Conda, the same isolated reader modules and the
local caches from the full-report check. Run
`python -B -m scripts.report_cn_advanced_notices SCOPE --cache LOCAL_CACHE --save`
for the server and both quantitative scopes. Reproduce the
private scan with `python -B -m scripts.report_cn_advanced_scan --save`
in the original Windows environment with local simplified Chinese
OCR. Keep all source bytes on their original hosts. Verify only
the approved digests, locations and evidence classifications
across hosts. After the full columns and supplementary registers,
run `python -B -m scripts.report_cn_advanced_context --save`
on the server. The [reader](../../scripts/cn_advanced_notices.py)
and [reconciliation](../../scripts/report_cn_advanced_context.py)
produce digest
`f2c4d2073193c5617bae85227d929a022c62bc95c94dacc8e897c4709ec85553`.
No pricing, trading, sealed observation or historical input change.
