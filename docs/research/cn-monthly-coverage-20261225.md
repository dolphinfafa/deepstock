# C1 input coverage and listing review

The [registered decision](cn-monthly-c1-preregistration-20261224.md)
remains blocked. This review checks the identity, completeness and timing
of source data. It constructs no investable universe and evaluates no
market returns. The original reports, receipts, policy and four-date
sample stay unchanged.

## Development evidence

The server completed the offline audit at 17:40:09 UTC on December 24
at `ce5f70e`. The 2,674 common sessions cover January 2010 through
December 2020, including warm-up. The master intersects 3,086 listings,
including 53 delistings. The audit checked 19,548 distinct versions,
comprising 6,172 issuer requests, 13,370 session requests and six shared
calendar and master requests.

| Observation class | Security-days |
| --- | ---: |
| Expected from dated listings | 6,313,226 |
| Quoted | 5,977,679 |
| Missing quote with a confirmed full halt | 306,632 |
| Missing quote without adequate halt evidence | 28,915 |

The last three rows sum to the first. No daily quote fell outside the
master or the recorded listing interval. [Historical code handling](cn-monthly-identity-20261224.md)
matched 10,324 duplicate pairs. This checks consistency within the provider
extract. Historical completeness still requires independent evidence.

### Why quotes were missing

The [original 46 intervals](cn-anchor-suspensions-20261224.md) matched
21,358 absences across the full calendar. The [supplement](cn-listing-supplement-20261225.csv)
adds 7,557. Its 30 rows include three warm-up cases contributing 442
observations. Two of the other 27 continue the original year-end checks
for 000033.SZ and 600656.SH through the start of delisting trading.
The original table uses artificial January 1 bounds for those two checks.

The combined table has 74 spells for 71 securities. Matching required
equality of actual and documented symbol sets on **every** session,
including dates without a gap. The check failed closed on overlapping
intervals, unused notices, a different calendar or altered evidence.
All 28,915 absences matched. No quote or already-confirmed halt was
counted. The 2,011 separate quote disputes remain in the audit.

Intervals include the first day of listing suspension and exclude the
endpoint. There were 47 restorations of listing, 14 starts of delisting
trading, four direct delistings and nine artificial bounds at the end of
development. A listing event cannot prove an executable open. For example,
[000520.SZ](https://static.cninfo.com.cn/finalpage/2015-08-11/1201418045.PDF)
returned to listing on August 18, 2015 under a further trading halt.
Compare the [exchange notice for 600806.SH](https://www.sse.com.cn/disclosure/announcement/listing/c/c_20180522_4559446.shtml)
for a delisting trading period and the [601268.SH filing](https://static.cninfo.com.cn/finalpage/2015-11-30/1201819057.PDF)
for a withdrawal. The tables cite public notices, including third-party
reproductions and later accounts of older events. These were selected
after identifying the gaps. A match explains an exception retrospectively.
It cannot establish the information an investor saw that morning.

### Trading calendar checks

The adapter withheld 2,990 executable opens on quoted days. Each of the
2,011 untimed halt conflicts involved one untimed entry. Of these, 1,977
occurred in 2010 to 2012. Another 101 had uncertain timing, including
52 with an untimed suspension and a resumption on the same date.
A further 878 had a dated interruption covering 09:30.

A second read of all five endpoints on every day reproduced the session
totals. The table counts listed security-days before any portfolio filters.
The two right columns cover the first and subsequent four sessions of
each calendar month in the registered development period. They measure
potential execution-day issues without selecting positions.

| Check | 108 prior month-ends | 108 first sessions | 432 sessions 2 to 5 |
| --- | ---: | ---: | ---: |
| Expected | 266,050 | 266,086 | 1,064,792 |
| Quoted | 251,801 | 251,946 | 1,007,961 |
| Confirmed halt | 13,534 | 13,426 | 53,988 |
| Missing without adequate halt evidence | 715 | 714 | 2,843 |
| Untimed halt conflicts | 32 | 29 | 221 |
| Uncertain halt time | 3 | 2 | 20 |
| Confirmed opening delay | 53 | 34 | 154 |
| Withheld opens | 88 | 65 | 395 |
| Open outside supplied band | 5 | 0 | 20 |
| Both withheld and outside band | 4 | 0 | 16 |
| Distinct quotes with either problem | 89 | 65 | 399 |
| Inconsistent capitalization | 1 | 1 | 4 |

The 65 withheld first-session opens affected 39 months. Every first
session also contained at least one unexplained absence in the provider
data. No inference about fills, selection or performance follows from this
calendar count. The 108 cutoff observations include December 2011 and
end in November 2020.

All quoted names had supplied price bands. There were 395 opens outside
those bands, 366 above and 29 below. Of the 395, 337 fell on the listing
date, 43 on a restoration in the combined table and 15 on other dates
after a year of listing. All 58 cases beyond the initial listing date
involved securities at least 365 days old. A missing or contradictory
band must never default to an unlimited session.

### Dated exceptions to the price bands

The [opening notices](cn-opening-notices-20261225.csv) cover 58 observations
for 57 securities on 42 dates. Each filing explicitly removes the ordinary
daily price limit for the specified session. The table records the issuer,
session, date of disclosure, PDF pages counted from one, file digest and
source. These cases were selected after examining the band conflicts.
The 337 listing-date observations remain a separate class. A listing date
alone does not prove that no trading constraints applied.

Fifty-six of the selected notices were dated before the session. Two were
dated on the day of trading. Neither establishes availability before the
opening auction. Compare these cases.

- For 000509.SZ, the [January 9 notice](https://static.cninfo.com.cn/finalpage/2014-01-09/63466611.PDF)
  was followed by a [temporary halt](https://static.cninfo.com.cn/finalpage/2014-01-10/63471139.PDF)
  from the opening that day. The [January 14 notice](https://static.cninfo.com.cn/finalpage/2014-01-14/63482244.PDF)
  identifies January 14 as the actual first trading day after the reform.
- For 000520.SZ, the [December 18 notice](https://static.cninfo.com.cn/finalpage/2015-12-18/1201844011.PDF)
  states when trading resumed after the separate August restoration.
- The [correction for 600385.SH](https://static.cninfo.com.cn/finalpage/2014-08-02/1200096190.PDF)
  retains the exemption in the [July 31 notice](https://static.cninfo.com.cn/finalpage/2014-07-31/1200090979.PDF)
  and changes the applicable intraday halt procedures. The absence of
  a daily band gives no assurance of continuous trading.
- The [600751.SH notice](https://static.cninfo.com.cn/finalpage/2013-05-28/62529561.PDF)
  distinguishes the June 4 A-share event from the June 7 B-share event.
  Verify the security class even when the issuer matches.

No exception supplies a fill price, validates an intraday timestamp or
changes the archived bands. The report compares the full set of keys
against the reviewed table and counts overlaps without double counting.
It never downloads or imports the referenced filings.

### Capitalization and publication timing

All 15 inconsistent capitalization observations belonged to 603882.SH
between September 22 and October 20, 2020. The float share count and
capitalization both exceeded their corresponding totals. The float
changed on September 22 and the total changed on October 21. At both
boundaries the reported share counts coincide. The proportional difference
in the two share counts explains the corresponding valuation ratio to
within one part per million across all 17 dates, including both controls.

The [September 17 notice, pages 5 and 6](https://static.cninfo.com.cn/finalpage/2020-09-17/1208449730.PDF)
reported 1,603,000 shares listing on September 22. Both the total and
the unrestricted share count move from 457,884,577 to 459,487,577.
The filing separately describes six-month transfer restrictions on
205,000 shares belonging to executives. The [third-quarter report, pages 10 and 11](https://static.cninfo.com.cn/finalpage/2020-10-28/1208625952.PDF)
later dates the registration to September 15. The earlier announcement
was available before the September month-end. Its table matches both
observed changes to within one share. Preserve the discrepant extract.
Require a reviewed definition of shares outstanding, tradable float and
effective dates before admitting a replacement.

The [issuer review](cn-monthly-input-review-20261224.md) reconciles
1,496 unknown treatment days, 11 conflicting profit keys, three rejected
histories and four empty histories. Of eight unknown treatment observations
at month-ends at least one year after listing, three were confirmed halts
and five had quotes. Neither trading activity nor a same-day publication
resolves the unknown status at the cutoff.

The [filing comparison](cn-filing-review-20261225.md) checks the two
former listings behind the 71 missing publication slots. It compares 47
original documents to the archive. Some updates reverse the sign of the
earlier amount. No later amount may inherit an earlier publication date.

## Reproduction

Run on the input host in the `deepstock` Conda environment. The first three
checks read only the pinned development archive and report to standard
output. The admission command writes a new timestamped report and updates
the latest pointer. Exit 5 indicates that the completed audit found
blockers. Preserve earlier reports.

```bash
conda run -n deepstock python -m scripts.report_cn_anchor_suspensions
conda run -n deepstock python -m scripts.report_cn_listing_gaps
conda run -n deepstock python -m scripts.report_cn_opening_checks
conda run -n deepstock python -m scripts.report_cn_panel_admission --scope development --mode complete
```

| Evidence | SHA-256 |
| --- | --- |
| Development issuer versions | `bc4564809e9a6cb2510bc58510768c33ff2cc6705d17ae0f8de157fc2908361f` |
| Development session versions | `79a42128c1630dea3efffc836863e3399920fa119486b19eaf7f9dbd2af6c571` |
| Complete development report | `44ba0c1a42b8779252d3d148d2a8c781497f4ef5b80e1e1cabff1ba7901f9f25` |
| Original disclosure table, LF | `06f07de883d7ee980fac842d17a2c2e32ff200ac196dfc015a94aa1cb255d169` |
| Supplemental disclosure table, LF | `8d2cd73e7bb83b27919feebc070292161a84067ea57a433e19a2ebae243e7bb4` |
| Opening notices, LF | `ec723f6780b6d9962f59da7ee34c993d97a8c1523697ebb17a47fa53d43d4bd9` |
| Gap report with final LF at `404afe1` | `2e6432aa8e1d39d26cd1f5dd07d92f8ddd96e4db8e59d9dd51e350b9e3200127` |
| Opening report with final LF at `62c69c0` | `afc7f7df52b4d861b411cbcdeecbf2eab19f99450d938b2990687aa796a90d22` |
| September 17 notice 2020-081 | `d402347cc26e327d6bb18e4eea30e85d2fc20a4c0f8d44d3405fa546f9f7b5b2` |

The isolated and production gap checks each reread 5,354 versions and
returned byte-identical summaries. Both regenerated the original four-day
sample digest. No additional QMT login or raw-data transfer was needed.
