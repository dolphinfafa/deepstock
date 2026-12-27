# What changed in eight filings around the 2024 earnings sample

December 27, 2026. Three issuers filed non-reliance notices,
four quarterly amendments matched exact periods and one issuer
amended a same-date earnings report. These eight filings relate
to seven of the 200 events, from 174 issuers. **Only one event
overlaps the 37 earlier-only accounting comparisons. None overlaps
the four that also cleared the timing screen.** This does not
prove that the other announcements were correct or arrived in time.
Later corrections cannot veto an earlier observation in real time.

## Filing-level findings

The table uses calendar filing days relative to the acceptance
day of the results event in New York. Indices start at zero.
The [initial calendar](us-amendment-calendar-plan-20261227.md) used
the retained submissions, including pre-event metadata.
The [context review](us-amendment-context-plan-20261227.md) checks
the three cached primary notices against the underlying SEC response.
The linked SEC filings provide the explanations for all eight.

| Index | Filing | Days | What the filing addresses |
| ---: | --- | ---: | --- |
| 9 | [FLEETCOR 8-K](https://www.sec.gov/Archives/edgar/data/1175454/000162828024008055/flt-20240226.htm) | +22 | Its Item 4.02 warning extends to the 2023 earnings release for balance-sheet and cash-flow matters. This is the only overlap with the 37 accounting and 35 publisher checks. The notice does not establish a change in EPS. |
| 35 | [Starbucks 10-Q/A](https://www.sec.gov/Archives/edgar/data/829224/000119312524037988/d789711d10qa.htm) | +17 | Part II Item 5 trading-plan disclosure. The company states that the financial statements were unchanged. |
| 55 | [Ceridian 10-Q/A](https://www.sec.gov/Archives/edgar/data/1725057/000095017023062419/cday-20230331.htm) | -170 | Prior quarter ended March 2023. Customer funds and corresponding obligations in Canada, presentation and controls. The amendment was already available by the earlier-only clock. |
| 80 | [Cadence 8-K/A](https://www.sec.gov/Archives/edgar/data/813672/000081367224000091/cdns-20240422.htm) | +1 | Changed the description of first-quarter bookings from a record to second highest. Filed after the decision cutoff. |
| 92 | [Discover 8-K](https://www.sec.gov/Archives/edgar/data/1393612/000119312524265265/d875437d8k.htm) | +222 | Item 4.02 explicitly includes the March 2024 quarter in its list of affected statements. |
| 92 | [Discover 10-Q/A](https://www.sec.gov/Archives/edgar/data/1393612/000139361224000074/dfs-20240331.htm) | +250 | Same quarter as the [original 10-Q](https://www.sec.gov/Archives/edgar/data/1393612/000139361224000032/dfs-20240331.htm). The additional spacing-based exhibit check supplied this exact period. The initial current-period match was blank and stays blank. |
| 112 | [Elevance Health 10-Q/A](https://www.sec.gov/Archives/edgar/data/1156039/000115603923000102/elv-20230630.htm) | -292 | Prior quarter ended June 2023. Adds missing inline XBRL tags in Part II Item 5. |
| 175 | [ADM 8-K](https://www.sec.gov/Archives/edgar/data/7084/000000708424000034/adm-20241104.htm) | -13 | Earlier segment disclosure, including fiscal 2023 and the first two quarters of 2024. A notice for the issuer does not directly establish a September 2024 quarter change. |

Trailing year Item 4.02 coverage is issuer-specific, irrespective
of whether the notice mentions a particular sample period.
[Form 8-K](https://www.sec.gov/files/form8-k.pdf) also allows
non-reliance notices about audit reports and interim reviews.
An exact issuer, date and form match is required for periodic
amendments. An 8-K/A carrying the same report date and Item 2.02
is tracked separately from the periodic forms and Item 4.02.

## Coverage and clocks

The initial lookup has 183 current and 181 comparative originals.
All 364 still have their original form and date. For the other
17 events the blank field does not establish the absence of an
amendment. The [original exhibit review](us-prior-only-results-20261227.md)
contributes 57 durations in 44 events. For 43, both dates agree
with the original periodic selection. For the other 14, the
exhibit shows a quarter while the original selection is a year.
No 10-Q was found on either corresponding end date. A 10-K
does not supply those quarterly originals. The separate repeated
pair agrees on both dates, and 12 of the 13 additional durations
agree, with both dates newly searched at index 92.

Of the four unique periodic amendments, two were eligible strictly
before the event under the original prior-day and 30-minute rule.
Both related to comparative quarters. The other two arrived after
the decision cutoff. All four had one earlier original of the
same form and period. One issuer-level notice was already eligible,
two came after the cutoff. None of the eight was accepted in the
interval between the event and its cutoff. No statement here
establishes historical subscriber delivery.

| Complete post-event window to December 31, 2024 | Events | With a current periodic original | Periodic amendments | Item 4.02 | Same-date Item 2.02 amendments |
| --- | ---: | ---: | ---: | ---: | ---: |
| 30 days | 198 | 181 | 1 | 1 | 1 |
| 90 days | 150 | 138 | 1 | 1 | 1 |

Each row includes the same three post-event filings, at indices
35, 9 and 80 respectively. Discover lies outside both windows.
Late-year events without a complete follow-up window are excluded
from that denominator. These are descriptive event counts. No
rate for all SEC filers or earnings revisions follows from them.

One [personnel filing](https://www.sec.gov/Archives/edgar/data/916365/000091636523000037/0000916365-23-000037-index.htm)
had a February 9, 2023 filing day but a February 17 acceptance.
Only that accession was excluded, after verifying its identity,
dates, Items 5.02 and 9.01 and absence from the results events.
No replacement clock was assigned.

## Reproduction

- [Calendar](../../scripts/report_sec_amendment_calendar.py)
  `76059e807fa807ea4ba224c046a5d20d382cc72ee736dc95a6ffd56cbaf696f1`.
- [Context](../../scripts/report_sec_nonreliance_context.py)
  `bff9b58bdcaf466a4534161948f10379db14a1e4db1988b9bf4d6bba7284048a`.

Both replays are offline on the quantitative computer. The context
stores metadata, receipt hashes, section hashes, clause offsets
and timing membership. It does not store copied filing prose.
No issuer was removed, no accounting observation was rewritten
and no price, portfolio, trade or sealed observation was used.
