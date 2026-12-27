# Which C1 input problems occur together

December 27, 2026 in China. Among the **231,696 originally
normal issuer-months with a quote**, the later issuer-clock
diagnostic leaves 291 incomplete long histories and 140 missing
earnings calculations. They have no common observation. Another
150 with complete long histories and a positive denominator
have a rate, identity, quantity or capitalization question.
**581 is a count for these particular checks.** It omits
questions about timing, financial versions, price bands and
execution. It cannot establish the count of eligible stocks.

Follow the [original plan](cn-activity-components-plan-20261227.md).
This uses the [development calendar](cn-monthly-c1-preregistration-20261224.md)
and retains the two failed coverage decisions. No eligibility
mask, factor, book, return or trial was produced.

## Accounting for the full history

The 108 prior month-ends from December 2011 through November 2020
contain 253,720 observations aged 365 calendar days or more.
The [original overlap](cn-joint-coverage-results-20261227.md)
identified 39,003 with checks and 16,798 with at least one
separate subsequent marker. All 253,720 match the independently
built activity calendar in the same order. Later warnings do
not appear in the per-cutoff matrix.

| Original status | With quote | Without quote | Total |
| --- | ---: | ---: | ---: |
| Normal | 231,696 | 11,956 | 243,652 |
| Warning | 8,053 | 2,007 | 10,060 |
| Unknown | 5 | 3 | 8 |
| All | 239,754 | 13,966 | 253,720 |

The 13,966 comprise 13,251 suspensions and 715 suspensions of
listing under the original classification. Of the quoted dates,
31 have a disputed halt and 22 have a known opening delay.
Three quotes lie outside the recorded price bands. Two of these
three have a withheld opening. A quote never resolves any of
these objections. Retain the [name and warning review](cn-risk-publication-results-20261227.md).

The original fiscal calculation exists on 247,445 observations.
The supplementary series adds 6,072 calculations and introduces
37 new gaps. The net increase is 6,035 to 253,480. Of the 6,072,
3,694 are the same-period candidates, including 2,961 with
all terms and varying column evidence. The remaining 2,378
are outside the candidate group. The 2,099 advances of an
already available period are a separate change. The
[documentary audit](cn-documentary-cutoffs-results-20261227.md)
reconciles all 240 remaining calculations.

## A joint count for each activity clock

The first column counts missing activity histories at 250 sessions.
The next two compare these histories with the original 6,275 gaps
and the newer 240. The last column includes histories without
positive turnover and the complete positive histories with at
least one objection. Count each issuer-month once within a column.

| Population and suspension evidence | Activity gaps | Either with original income | Either with supplementary income | Include no positive rate | Include other activity questions |
| --- | ---: | ---: | ---: | ---: | ---: |
| All, original | 1,543 | 7,703 | 1,753 | 2,003 | 2,172 |
| All, daily issuer | 348 | 6,610 | 588 | 1,194 | 1,369 |
| All, cutoff issuer | 302 | 6,576 | 542 | 1,148 | 1,323 |
| Quoted, original | 786 | 6,499 | 975 | 975 | 1,143 |
| Quoted, daily issuer | 293 | 6,020 | 484 | 484 | 658 |
| Quoted, cutoff issuer | 291 | 6,018 | 482 | 482 | 656 |
| Normal with quote, original | 636 | 5,691 | 774 | 774 | 918 |
| Normal with quote, daily issuer | 293 | 5,359 | 433 | 433 | 583 |
| Normal with quote, cutoff issuer | 291 | 5,357 | 431 | 431 | 581 |

The two issuer comparisons accept suspension evidence strictly
before the daily or monthly boundary respectively. Evidence
available by a later cutoff cannot repair the earlier daily
record. Initially 30 of the 1,543 long gaps coincide with one of
the 240. Both later diagnostics have zero such overlap. Of the
613 complete histories with no positive long rate, seven coincide
with an unavailable annual report. None has a month-end quote.

Under the cutoff comparison, [299 short histories](cn-activity-history-results-20261227.md)
precede listing for part of the window. Of these, 288 have
month-end quotes. All three remaining incomplete cases are
different uses of the 15-day conflict on 603882.SH. Together
they account for all 291 quoted incomplete histories. No missing
pre-listing days can be supplied by an additional download.
The 150 further questions among originally normal quoted dates
include 120 rate, 42 capitalization, 12 identity and six zero
rate issues. These categories overlap. All 150 have a fiscal
calculation. Original quote dates and repeated uses stay separate.

At 20 sessions the corresponding original, daily and cutoff
activity gaps are 760, six and two. The counts without a
positive rate are 8,295, 9,003 and 9,007. For normal quoted
observations there are 26, two and two incomplete windows.
A zero short numerator cannot by itself invalidate a positive
long denominator. Never add the two widths together.

In the normal quoted group at the cutoff, incomplete long windows
occur on 76 month-ends and earnings gaps on 29. The union covers
79. The largest union is 64 on May 29, 2020, of which 62 are
financial. The month-by-month breakdown balances every count for
all three clocks for all, quoted, and normal quoted observations.

## Prior comparisons and sign changes

Join the 8,411 financial changes and 19,068 comparison records by
permanent code and exact date. The intersection is 650 and the
union 26,829. There are no comparisons among the 3,694 candidates
or among the 240 gaps. The 143 ambiguous records have no
alternative signed result. A hypothetical sign change here
concerns trailing parent income only.

| Comparison | Months | Evidence at its own standard | Open | Sign change | Of which open | Explicit before amount among sign changes |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Different interim amounts, four roles | 17,432 | 9,427 | 8,005 | 309 | 127 | 23 |
| Opposite interim signs, two linked amounts | 1,493 | 853 | 640 | 195 | 97 | 23 |

The first evidence column includes 121 conditional demonstrations,
eight with a change of sign. The second row never certifies all
four roles. There are 504 different issuer-months with a
hypothetical opposite sign, 464 with a quote and 414 with an
originally normal flag and a quote. Of the 224 open cases, 185
are in that last subset. The [next review](cn-open-signs-plan-20261227.md)
covers all 55 open period pairs across 45 issuers. It retains
both standards and the [earlier findings](cn-comparative-captions-results-20261227.md).

## Offline evidence on the development server

Use Conda `deepstock`, the existing local input archive and the
unchanged 12 GiB reserve. Run the grid with `--rebuild` to repeat
the source calculation, or without options to check the frozen
result. Run the other two modules with `--save`. Subsequent
comparison labels are retrospective evidence and cannot supply
a historical signal. The matrix packs Boolean columns in little
bit order for each row. Its ordered population and payload have
separate digests.

| Record | SHA-256 |
| --- | --- |
| [Development grid](../../scripts/report_cn_component_grid.py) | `d8692e0c98f42c64150b8cffc671a90ddd3183276b80855f4f83731f7db89e47` |
| Ordered keys | `6bf18e091eaf73124ea7a6c436985a9329eb20dfc3d53c7993ec282e50ffa965` |
| [Source join](../../scripts/report_cn_component_terms.py) | `2589c40fb2502ea60cbd6c57dcd1f889a7f7e5ac2375a78cadfd094fe14c93c4` |
| [Coverage register](../../scripts/report_cn_component_profiles.py) | `58f2097a5fc914ac8c5a0d993a448d08f84f4f3fcb6ae7437b92ed1fedeee866` |
| Packed rows | `04445de68b90872a4f949c563e2c162a4b3569a720b0bcd0fd114d77b6873ed3` |
