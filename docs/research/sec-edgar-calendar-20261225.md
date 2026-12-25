# EDGAR calendar review, December 25, 2026

## Collection on December 24, New York time

The [SEC announcement of December 15](https://www.sec.gov/submit-filings/edgar-news-announcements/edgar-will-be-closed-dec-24-2026-dec-25-2026)
closes EDGAR on December 24 and 25 and identifies December 28 as the
next filing day. This notice supersedes the earlier [regular holiday
list](https://www.sec.gov/submit-filings/filer-support-resources/edgar-calendar).
[NYSE hours](https://www.nyse.com/trade/hours-calendars) show a 13:00
Eastern close on December 24.

- Preserve the exchange session and its 09:00 decision cutoff. An 8-K
  accepted on December 23 at 17:30:00 Eastern may still map to December 24.
  One second later the policy sets public time to December 28 at 06:00.
- Scheduled SEC polling and daily index checks skip closed EDGAR days.
  On December 28 the previous filing day is December 23. Its successful
  reconciliation remains valid. Preserve earlier polls and run records.
- A closed EDGAR day has no SEC feed coverage denominator or daily index
  requirement. The live pilot still requires at least 95% of Nasdaq's
  full 960-minute 04:00 to 20:00 window. A day in progress cannot count.
- The archive builder still checks every ordinary federal workday.
  Registered exceptions need evidence from the daily listing or an
  HTTP 404. The current archive policy has no December 24, 2026 exception.
  An extension through that date would require a separate evidence review.

## Verification after the New York date closed

At 05:01:12 UTC on December 25, a read-only Windows audit confirmed
14 consecutive complete XNYS sessions from December 7 through 24. An
independent count marked every minute within 120 seconds of a successful
poll. It matched all 14 Nasdaq windows and all 13 required SEC windows.
The minimum counts were 944 and 932 minutes respectively out of 960.

On December 24, Nasdaq recorded 941 successful polls covering 960 of 960
minutes with no gap. The 92 events assigned to that decision session
had all been accepted and first observed on December 23. The database
contained zero December 24 acceptances and no conflicting public times
in the affected interval. The December 23 daily index remained reconciled.

The SEC process that had started before the calendar change continued
through its usual window. It recorded 969 successful polls and one
`invalid_structure` response, zero new accessions and a `partial` run.
The original rows remain intact. The closure makes SEC coverage and
index reconciliation inapplicable on December 24. The [pilot checkpoint](sec-event-progress.json)
records only the updated session count and verification dates. The
original study used the 13 sessions available at its own preflight.

## Source register

Add a full closure to `EDGAR_SPECIAL_CLOSURES` only with dated evidence.
Do not infer future closures from these dates or a missing feed.

| Additional full-day closure | Evidence |
| --- | --- |
| 2014-12-26 | [Executive Order 13682](https://www.govinfo.gov/content/pkg/FR-2014-12-10/pdf/2014-29121.pdf) and a retained absent-index capture under A2 |
| 2018-12-05 | [SEC national day of mourning](https://www.sec.gov/newsroom/whats-new/edgar-be-closed-wednesday-december-5-2018) |
| 2018-12-24 | [SEC filing holiday](https://www.sec.gov/newsroom/whats-new/december-24-2018-federal-holiday-edgar-filing-purposes) |
| 2019-12-24 | [SEC year-end closure](https://www.sec.gov/newsroom/whats-new/edgar-will-be-closed-tuesday-december-24-2019-wednesday-december-25-2019) |
| 2020-12-24 | [SEC year-end closure](https://www.sec.gov/filergroup/announcements-old/edgar-holiday-closure-2020) |
| 2024-12-24 | [SEC year-end closure](https://www.sec.gov/newsroom/whats-new/edgar-closed-24-25-december-2024) |
| 2025-01-09 | [SEC national day of mourning](https://www.sec.gov/newsroom/whats-new/edgar-closed-january-9-2025) |
| 2025-12-24 and 2025-12-26 | [SEC year-end closure](https://www.sec.gov/newsroom/whats-new/edgar-will-be-closed-december-24-2025-through-december-26-2025) |
| 2026-12-24 | [SEC year-end closure](https://www.sec.gov/submit-filings/edgar-news-announcements/edgar-will-be-closed-dec-24-2026-dec-25-2026) |

[December 24, 2015](https://www.sec.gov/files/info/edgar/ednews/edgar-early-closure-122415.htm) had a partial filing day.
The full-day test keeps it open. [June 18, 2021](https://www.sec.gov/filergroup/announcements-old/edgar-closed-june-18-2021)
and [December 24 and 31, 2021](https://www.sec.gov/filergroup/announcements-old/edgar-will-be-closed-friday-december-24-2021-friday-december-31-2021) already fall
under the observed federal holiday rules.

## Effect on the frozen development run

A read-only comparison used the [original files and ledger](sec-m3-development-20261224.md)
on Windows. Six additional closure dates through 2024 have a retained
`not_found_closure` record, a capture ID and zero index rows. Applying
the next EDGAR day rule to the 40,519 mapped development events with
the same 30-minute lag changed the following two decision dates.

| Accepted, Eastern | Item | Source filing date and original session | Revised policy session |
| --- | --- | --- | --- |
| 2018-12-21 17:42:11 | 5.02 | 2018-12-24 | 2018-12-26 |
| 2019-12-23 20:44:25 | 1.01 | 2019-12-24 | 2019-12-26 |

These are derived policy times. The source filing dates remain as received.
Neither accession matched the 1,280 H2 or 4,703 H3 selected rows.
The benchmark date column matched all 2,516 XNYS development sessions.
The five-session horizon leaves 2,512 possible entry dates.

The Item 5.02 date belongs to the H2 exclusion set. Under the fixed
ten-session guard and 250-session radius, one selected event's candidate
dates would gain December 10, 2018 and lose January 10, 2019. No change
was found in H3 control dates for the retained mapped events. This check
holds the mapped universe and selected identifiers fixed. It cannot
establish revised membership, realized draws or revised null statistics.

Run `python -B -m scripts.audit_sec_event_calendar` inside the Windows
`deepstock` Conda environment to check the pinned evidence. The comparison
does not open a new trial, sample controls or compute returns. The original
event file, results, report and two ledger rows remain authoritative for
what ran at `b93b656`. Keep the four-evaluation review incomplete and the
2025-2026 study holdout closed.
