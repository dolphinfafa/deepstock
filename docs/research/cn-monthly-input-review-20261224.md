# C1 development input review

The [registered rules](cn-monthly-c1-preregistration-20261224.md) are
unchanged. This review concerns historical data availability only.
The dates below identify public notices. No narrative summary, inferred
name or later revision may enter a signal or clear a coverage blocker.

## Issuer coverage

The offline issuer audit at `1ef1370` verified 6,178 private versions
covering 3,086 mainland listings, including 53 delistings in the window.
It checked 108 month-ends from December 2011 through November 2020.
The version-set SHA-256 was
`bc4564809e9a6cb2510bc58510768c33ff2cc6705d17ae0f8de157fc2908361f`.
The corresponding report SHA-256 was
`6cb7934d2bca072ca21bf9e60e28d0c416488684d81375b12595a91584ae9bea`.

| Trailing income at the cutoff | All listed issuer-months | Listed at least 365 calendar days |
| --- | ---: | ---: |
| Available | 259,238 | 247,445 |
| Incomplete components | 6,733 | 6,204 |
| No publication yet visible in the archive | 71 | 71 |
| Conflicting component | 6 | 0 |
| Rejected history | 2 | 0 |
| Total | 266,050 | 253,720 |

Each count applies before any portfolio filters. Check the actual publication
date strictly before each cutoff. The archive received 141,095 rows.
Three histories with 87 rows included pre-listing periods ending in May or
August. The quarter-based validator rejected all three histories. The
remaining 141,008 rows include 653 actual disclosures after the development
boundary. Those disclosures could not supply a value in development. Four
empty responses and 11 conflicting keys across ten issuers remain blocked.
Both update flags occurred in every conflict. Choosing the current update
would introduce information unavailable to the earlier investor.

An independent chronological replay found missing components for 432
issuers after a year of listing. The prior annual was missing alone in
6,045 cases, the prior same-period result alone in 135, and both in 24.
The 6,069 cases lacking a prior annual split into 4,723 with a publication
on or after the cutoff within development and 1,346 still absent at the end.
Of those 4,723, the nominal date preceded the cutoff in 4,613 cases.
That earlier date cannot establish which version an investor could read.
The 71 cases with no visible publication involved just two issuers whose
first archived publications arrived later. The four empty responses
contributed none of those 71.

## Treatment at month-end

The archive had 1,496 unresolved issuer-days with a notice dated on the
effective day. Of these, 1,424 were listing days. A total of 69 fell at
cutoffs and eight remained after a year of listing. The eight span seven
cutoffs. Five transitions had ordinary names on both sides. The other
three involved risk warnings. A neighboring label cannot establish the
status on an intervening date.

| Exchange code | Cutoff | What the public record establishes |
| --- | --- | --- |
| 000958.SZ | 2013-04-26 | The [issuer's subsequent notice](https://epaper.stcn.com/paper/zqsb/html/2014-04/02/content_560207.htm) dates the delisting warning to May 2. A change from one warning category to another still requires an effective date. |
| 600074.SH | 2013-04-26 | The [contemporaneous notice](https://epaper.stcn.com/paper/zqsb/page/1/2013-04/26/B130/20130426B130_pdf.pdf) specifies May 2 for resumption and the warning. A [later filing](https://epaper.stcn.com/paper/zqsb/page/1/2014-05/06/B003/20140506B003_pdf.pdf) describes April 26. Retain the disagreement. |
| 002568.SZ | 2015-07-31 | A [July report](https://epaper.stcn.com/paper/zqsb/page/1/2015-07/31/B082/20150731B082_pdf.pdf) and the [December registration notice](https://static.cninfo.com.cn/finalpage/2015-12-23/1201852692.PDF) show why a proposed name change is weak evidence. The latter explicitly retains the stock abbreviation. |
| 002400.SZ | 2018-03-30 | The [March board disclosure](https://static.cninfo.com.cn/finalpage/2018-03-29/1204534885.PDF) proposes an abbreviation change. A [May filing](https://static.cninfo.com.cn/finalpage/2018-05-30/1205013179.PDF) uses the new abbreviation. Neither fixes the exact trading date of the change. |
| 002929.SZ | 2019-04-30 | The [listing document, page 21](https://static.cninfo.com.cn/finalpage/2020-12-28/1208994899.PDF) records the board resolution on April 29. Board approval alone does not establish the exchange effective time. |
| 002033.SZ | 2020-03-31 | The [March 31 resolution](https://disc.static.szse.cn/disc/disk02/finalpage/2020-03-31/4348bb9f-a8ae-4f90-8179-33f80c245cae.PDF) bears the old abbreviation and approves a change. An [April filing](https://static.cninfo.com.cn/finalpage/2020-04-16/1207505779.PDF) bears the new one. |
| 600090.SH | 2020-06-30 | The [issuer notice, archived copy](https://www.cczq.com/home/uploads/2020/06-30/09-06-520985-410052056.PDF) names June 30 as the starting date, specifies a halt that day and places trading under the warning on July 1. Distinguish notice, halt and resumption. |
| 002411.SZ | 2020-10-30 | The [annual report, page 130](https://static.cninfo.com.cn/finalpage/2021-04-30/1209891382.PDF) records an October 30 proposal and November 16 shareholder approval. A [November 3 notice](https://disc.static.szse.cn/disc/disk02/finalpage/2020-11-03/266551a2-9f5a-404b-aa95-9c1c6a7825d0.PDF) still bears the prior abbreviation. |

Later documents explain differences retrospectively. The company name,
the proposed ticker label, the exchange status and the first tradable
session are separate facts. Require dated exchange evidence before
altering a status. Preserve both the conflicting extract and its version.

## Early warm-up sample

The first 60 development sessions, January 4 through April 2, 2010, had
101,480 expected observations. They split into 97,340 quotes, 2,580
confirmed halts and 1,560 absences. The previously selected
[46 disclosure intervals](cn-anchor-suspensions-20261224.md) overlapped
1,380 absences. The other 180 span three securities for 60 sessions each.

| Code | Documented suspension | Documented resumption |
| --- | --- | --- |
| 000732.SZ | [May 11, 2007](https://static.cninfo.com.cn/finalpage/2008-04-25/39118780.PDF) | [September 30, 2010](https://money.finance.sina.com.cn/corp/view/vCB_AllBulletinDetail.php?id=609720&stockid=000732) |
| 600372.SH | [May 11, 2009](https://static.cninfo.com.cn/finalpage/2010-09-13/58431236.PDF) | September 20, 2010 |
| 600870.SH | [May 27, 2009](https://static.cninfo.com.cn/finalpage/2011-07-29/59741467.PDF) | May 14, 2010 |

All 54 opens outside the supplied bands exceeded the upper band. Of these,
52 occurred on the master listing date. For the two existing listings,
the [000776 notice](https://static.cninfo.com.cn/finalpage/2010-02-10/57599475.PDF)
and the [000017 notice](https://epaper.cs.com.cn/zgzqb/html/2010-03/16/nw.zgzqb_20100316_3-D038.htm?div=-1)
explicitly remove daily price limits on February 12 and March 18,
respectively. One cannot infer an unlimited session from an outlier or
from a listing date. Separately, the adapter withheld 116 opens due to a
halt conflicting with the existence of a quote. Counts of distinct issues
may overlap. The early sample is descriptive and supplies no estimate of
market-wide error rates. Neither the frozen QMT query nor the original
disclosure table was expanded.
