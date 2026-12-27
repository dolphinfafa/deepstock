# What the unfiltered SEC submissions add

December 27, 2026. The [local review](us-notice-calendar-plan-20261227.md)
found **four exact period matches across 200 events**. None is
among the [37 accounting checks, 35 publisher-clock checks or four combined checks](us-prior-only-results-20261227.md).
None supplies a missing 10-Q, 10-K or a historical receipt.

The original local submission tables already contained the
9,085 in-range 8-K, 10-Q and 10-K entries and their amendments.
They did not retain the notice forms. All 456 original SEC API
responses were still available on the quantitative computer.
Authenticate the manifest, URL, issuer, observation time, digest,
filing-count declaration and every column length. Limit the rows
to January 1, 2022 through December 31, 2024 before checking form
types. The original six-form register was reproduced exactly.

| Reconciliation | Result |
| --- | ---: |
| Issuers, all sample events | 174 |
| Original rows before the form filter | 87,451 |
| Distinct form tags | 97 |
| NT 10-Q / NT 10-K | 7 / 3 |
| Issuers with at least one such notice | 7 |
| Events on those issuers, any period | 8 |
| Distinct event, role, form and end references | 397 |
| Events with a documented end | 187 |
| Exact notice matches, current / earlier period | 3 / 1 |

The 187 include the [four primary dates](us-missing-dates-results-20261227.md).
Deduplicate a duration across sources. A control search for a
different duration cannot supply another reference. Preserve
all six notices unmatched to the exact sample period, including
two other Trimble quarters. Two notices have an acceptance date
in New York earlier than their filing day. Seven of the ten have
a later original within the archive. The other three are Trimble
quarters ending in March, June and September 2024.

## Exact issuer, form and period

| Sample | Period and notice | Timing and separate filing |
| --- | --- | --- |
| 28 Western Digital | [December 29, 2023 quarter](https://www.sec.gov/Archives/edgar/data/106040/000010604024000011/form12b-25.htm) | Filed February 8, 14 days after the announcement. The [10-Q](https://www.sec.gov/Archives/edgar/data/106040/000010604024000014/wdc-20231229.htm) came on February 12. Neither date explains the [different EPS values](us-spacing-exceptions-results-20261227.md) by itself. |
| 174 Trimble | [September 27, 2024 quarter](https://www.sec.gov/Archives/edgar/data/864749/000086474924000254/trmb12b-25q32024.htm) | The November 7 notice came after the November 6 decision. No matching 10-Q was found by December 31. |
| 175 ADM | [September 30, 2024 quarter](https://www.sec.gov/Archives/edgar/data/7084/000119312524256030/d826408dnt10q.htm) | The November 12 notice precedes the results by six days. The [10-Q](https://www.sec.gov/Archives/edgar/data/7084/000000708424000054/adm-20240930.htm) was accepted 1,789 seconds before the November 18 event. It misses the prior-only clock by both filing day and lag. |
| 176 Johnson Controls | [September 30, 2023 year](https://www.sec.gov/Archives/edgar/data/833444/000083344423000040/form12b-252023x11x29.htm) | The November 29 notice and [December 14 original](https://www.sec.gov/Archives/edgar/data/833444/000083344423000048/jci-20230930.htm) are both in 2023 and pertain to the prior annual period. |

Only ADM also has a retained [Item 4.02 lead](us-amendment-calendar-results-20261227.md).
Its earlier segment disclosure does not, on its own, identify an
error in that September quarter. Keep original issue, acceptance,
submission day, next decision and actual capture apart. Nothing
in this metadata diagnostic assigns a reason, infers a reporting
deadline, attributes a correction or changes the event inputs.

Run `python -m scripts.report_sec_notice_calendar --save` from
the quantitative computer's deepstock Conda environment. All
inputs are local, including the files referenced by the original
issuers' capture versions. The archive digest is
`e1f6d65fe909a4202ad8b55881d366e1663ee9e925eab651ab24b11c34648d43`.
The private calendar digest is
`3590b36f245100009bc4cae46d75b952d9440018d4234cbcc9988024d0d1bef6`.
No new data request, model, investment trial, registration,
sealed sample or service change.
