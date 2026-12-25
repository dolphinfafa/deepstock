# Can a 10-Q or 10-K accompany the results announcement?

**Use periodic reports to check the release when they arrive.** Under
the original 30-minute allowance, at most 40 of the 200 selected results
events have a matched periodic report early enough to consider. The other
160 include 17 unresolved cases. Even for those 40, this review cannot
establish historical receipt or when individual financial facts were
available. Preserve the original results exhibit and clock.

This extends the [source feasibility review](us-source-pilot-20261225.md)
with the same selected events. Commit `621d631` fixed the
[period and timing rules](us-periodic-plan-20261225.md) and `a7e6541`
recorded the [exhibit readings](us-periodic-ends-20261225.csv) before
looking up the corresponding periodic filings. No paid data, new SEC
collection job, investment trial or change to the original dates,
policy, holdout or order controls was involved.

## What was available by the original cutoff?

The [exact report matches](us-periodic-matches-20261225.csv) use only
the same CIK and fiscal end. They exclude amendments and reports filed
outside 2024. Each of 183 selected periods had exactly one match.
For 17 events the blank period means no search was attempted. A zero
in the matches column on those rows conveys no absence of a filing.

| Decision quarter | Events | Matched 10-Q | Matched 10-K | Possible 10-Q | Possible 10-K |
| --- | ---: | ---: | ---: | ---: | ---: |
| Q1 | 50 | 9 | 37 | 4 | 4 |
| Q2 | 50 | 44 | 0 | 12 | 0 |
| Q3 | 50 | 40 | 8 | 9 | 2 |
| Q4 | 50 | 39 | 6 | 7 | 2 |
| All | 200 | 132 | 51 | 32 | 8 |
| Original guidance subset | 32 | 18 | 12 | 4 | 0 |

Require a filing date on or before the decision day and an acceptance
time plus 30 minutes strictly before 09:00 New York time. Of the 183
matched reports, 89 have a later filing date. Another 54 were filed on
the decision day but missed the clock. A date-only screen would count
94 possible inputs, compared with 40 under both conditions. Of the 40,
17 were dated before the decision day and 23 were dated that day.

The periodic filing arrived at EDGAR after the corresponding 8-K in
174 cases and before it in nine. In 13 cases the SEC filing date followed
the New York date of acceptance. Seven of those 13 pass the necessary
timing conditions. These distinctions matter in the original sample.

| Release and periodic filing | Period end | Accepted in New York | Filed | Original decision | Check |
| --- | --- | --- | --- | --- | --- |
| [Hologic](https://www.sec.gov/Archives/edgar/data/859737/000115752324000153/a53890608ex99_1.htm) [10-Q](https://www.sec.gov/Archives/edgar/data/859737/000085973724000003/0000859737-24-000003-index.htm) | Dec 30, 2023 | Feb 2, 07:36:20 | Feb 2 | Feb 2 | Possible |
| [Boeing](https://www.sec.gov/Archives/edgar/data/12927/000001292724000007/a202312dec318kprex991.htm) [10-K](https://www.sec.gov/Archives/edgar/data/12927/000001292724000010/0000012927-24-000010-index.htm) | Dec 31, 2023 | Jan 31, 12:45:19 | Jan 31 | Jan 31 | Too late |
| [Intel](https://www.sec.gov/Archives/edgar/data/50863/000005086324000074/q124_earningsrelease.htm) [10-Q](https://www.sec.gov/Archives/edgar/data/50863/000005086324000076/0000050863-24-000076-index.htm) | Mar 30, 2024 | Apr 25, 18:20:43 | Apr 26 | Apr 26 | Possible, delivery unknown |

All three filings, releases and decisions are in 2024. Each linked
filing index confirms the displayed filing and acceptance times. This
does not measure when the local system could first retrieve or parse
a statement. No earlier information was assigned to any event.

## Reading the fiscal dates

Review the selected exhibit before using the submissions metadata.
Search for full dates next to results or a period heading and inspect
the nearby text. Follow financial tables, separately printed month and
year headers and numerical dates where the first apparent date is
unrelated. This is an assisted review of the chosen releases, with no
independent adjudication. The 183 identified ends include 169 text or
period headings, nine statement layouts, three numerical dates and two
explicit references to the corresponding fiscal report. The reader
checks each zero-based offset and the normalized UTF-8 fingerprint
from 96 characters before it through 384 after, bounded by the text.

- The [J.B. Hunt release](https://www.sec.gov/Archives/edgar/data/728535/000143774924012186/ex_653994.htm) refers to the prior annual filing
  before its table of current results. The March 31 table supports
  the [first-quarter report](https://www.sec.gov/Archives/edgar/data/728535/000143774924013384/jbht20240331_10q.htm). In the [Snap-on release](https://www.sec.gov/Archives/edgar/data/91440/000009144024000059/q32024pressreleaseforfiling.htm),
  September 28 is the current end and September 30 is a comparison.
  The [10-Q](https://www.sec.gov/Archives/edgar/data/91440/000009144024000062/sna-20240928.htm) uses September 28.
- Exclusions comprise six unclear period dates, four preliminary
  announcements such as [Insulet](https://www.sec.gov/Archives/edgar/data/1145197/000114519724000031/podd-2024x07x26ex991.htm), three presentations
  including [PNC](https://www.sec.gov/Archives/edgar/data/713676/000071367624000084/a2024baabconference_8k.htm), two missing exhibits, one operations
  announcement and one [subsidiary statement](https://www.sec.gov/Archives/edgar/data/936340/000093634024000090/dtegasexhibit991123123.htm).
  Reported amounts or a date in a footnote alone do not establish the
  parent's current fiscal period. These exclusions do not change the
  separate guidance reading or erase the original events.

## Reproduction

Use the existing deepstock Conda environment. Run
`python -B -m scripts.report_sec_periodic_coverage` for the pinned
public tables. Add `--native` only on the quantitative computer.
The [offline reader](../../scripts/report_sec_periodic_coverage.py)
verifies the original selection, exhibit text, submission manifest and
all 500 calibration pairs. The historic calibration wrote examples from
an unordered set. Check the full counts, mode and membership of every
recorded counterexample instead of depending on that iteration order.

All 200 original 8-Ks agree on CIK, accession, form, file date, document
and acceptance. The 174 local issuer files yielded 3,051 original
2024 8-K, 10-Q and 10-K metadata records. The canonical JSON fingerprint
of that subset is `25db8cd46b01c7566eeb7310869f9fd8c721e5184a9421e2682da56474ccfc91`.
The [SEC submissions API](https://www.sec.gov/search-filings/edgar-application-programming-interfaces)
provides filing history. This later archive cannot demonstrate that a
particular disclosure was observed in real time. No company facts,
periodic values or stock prices entered the timing test.
