# What the 2,112 disputed sessions can establish

December 26, 2026. Public notices and calendars add evidence on why a
stock had a trading record and a suspension flag on the same day. All
2,112 now have at least one dated lead. **That is not a count of usable
opens.** Only 381 pass the specific issuer test for a halt in the first
hour. Of these, 42 lack a precise interval on the earlier public calendar.
The earlier [status review](cn-status-evidence-20261225.md), all conflicts
and all withheld opening prices remain intact.

## Evidence by source

The [issuer lookup](cn-halt-followup-20261226.md) used 627 directory
responses covering 623 dates. A single report with the issuer code,
local publication date and an abnormal-movement title was found for
1,796 issuer-days, 1,058 in Shanghai and 738 in Shenzhen. All predate
the respective historical changes to the routine halt rule. Verify the
bytes of all 1,796 documents, including the 153 already in the archive.

| Original evidence | Disputes | Same-day title | Dated first hour with issuer and sign-off |
| --- | ---: | ---: | ---: |
| Calendar interval | 1,729 | 1,470 | 339 |
| Previously reviewed memo | 114 | 102 | 5 |
| Remaining cases | 269 | 224 | 37 |
| Total | 2,112 | 1,796 | 381 |
| Of which in monthly windows | 307 | 251 | 49 |
| Of which month-end or first session | 66 | 53 | 12 |

There are 264 references to both times and 118 to a duration from the
open. One document in this group lacks an unambiguous text-layer code
and sign-off, leaving 381. All 339 with a corresponding calendar give
the same 09:30 to 10:30 interval. All 12 focused readings agree with
the earlier focused review. Multiple mentions count once. A textual
sign-off is a check on attribution, not electronic signature validation.

The remaining documents include 1,308 without a halt or resumption
marker, 73 with a different type of reference, 12 with an end time,
three with duration only, nine without a usable date, eight with a
different date and one with mixed dates. In the full set, 27 miss the
strict code check, sometimes because the PDF duplicates code digits or
mentions another share class. Preserve those misses. Neither a title
nor the early exchange rules suffice to classify an opening.

## Secondary histories and unresolved cases

The [269 remaining cases](cn-halt-residual-plan-20261226.md) fall outside
the monthly windows. Of 420 retained memo pages on 112 historical codes,
198 have matching halt text. They supply 544 dated entries or 445 distinct
entries after removing duplicates within each security-day. Seventeen
dates match more than one page.

- 207 have a one-hour duration as the most specific unambiguous label,
  20 have an explicit first-hour interval, and two give an opening start.
- 19 indicate an intraday event, five indicate 13:00 and 11 give an
  afternoon reference. Two are contradictory. Three have no matching
  halt row. Among the 45 without a same-day issuer title, 42 have a
  matching dated memo.
- Of 37 first-hour issuer disclosures in this group, 34 add an opening
  anchor to a duration, one supports the explicit interval and two
  provide a separate source for contradictory memos.

### Five focused follow-ups

Five date-bounded issuer searches without a title filter returned 38
records. Keep the eight relevant documents, their actual publication
dates, the original status flags and the separate press receipt.

| Security and session | Evidence | Constraint |
| --- | --- | --- |
| 600615.SH, July 4, 2011 | The [July 5 filing](https://static.cninfo.com.cn/finalpage/2011-07-05/59634718.PDF#page=1) states a 13:00 start on July 4. [July 12](https://static.cninfo.com.cn/finalpage/2011-07-12/59663206.PDF#page=1) reports continuation. | The statement came the following day. No backdating. |
| 000587.SZ, August 29, 2011 | The [August 24 filing](https://static.cninfo.com.cn/finalpage/2011-08-24/59862207.PDF#page=1) and [August 29 check](https://static.cninfo.com.cn/finalpage/2011-08-29/59883904.PDF#page=1) both describe a halt starting August 24. The [August 29 bulletin](https://msn.finance.sina.com.cn/gp/20110829/0717262976.html) indicates an hour. | No independent start time for August 29 in those records. |
| 002388.SZ, September 17, 2013 | The [board filing](https://static.cninfo.com.cn/finalpage/2013-09-17/63089859.PDF#page=1) twice states resumption at the open. [September 23](https://static.cninfo.com.cn/finalpage/2013-09-23/63096787.PDF#page=1) refers to September 17 and 18 as trading days. | The historical feed flags suspension and resumption on September 17, then resumption again on September 18. |
| 600860.SH, July 11, 2012 | The [issuer](https://static.cninfo.com.cn/finalpage/2012-07-11/61250710.PDF#page=1) gives an hour from the open. | A memo cites an earlier resumption. |
| 002619.SZ, July 26, 2012 | The [issuer](https://static.cninfo.com.cn/finalpage/2012-07-26/61323663.PDF#page=1) gives 09:30 to 10:30 and a 10:30 resumption. | The memo set includes an all-day reference. |

## Verification

Use the server's `deepstock` Conda environment and the original server
archives. Run `scripts.report_cn_halt_memos`, `scripts.report_cn_halt_notices`
and `scripts.report_cn_halt_cases` as modules in that order. The second
module with `--save` verifies or creates the private observation
register required by the third. No provider requests are made on replay.

- Dated document set `97871e1dcc933ab22b2b5d332cfaf8f31b3d96f0fdb58a753e08ed621cea121b`.
- Timing review `02a308a99c9d8abe5bb26e70992e69822812c83275cdb4c765703087ccfad640`.
- Supplementary filings `6794c1432a60a1ce7e73427cbee6255f403b4e88d8e2772fde009038bf91fdf0`.

Use the [fixed activity comparison](cn-intraday-activity-plan-20261226.md)
as a separate source, including controls. A notice, a retrospective
calendar and a five-minute volume cannot prove a trade at the open.
No execution, price, risk status, admission, sealed data or strategy
parameters have changed.
