# Hidden 2021 labels on three later annual filings

December 28, 2026 in China. Both [additional fiscal
conflicts](us-periodic-reused-pairs-results-20261228.md)
involve December year-end companies. The printed annual
periods and unsegmented issuer contexts advance one year.
The hidden fiscal-year values show a jump of two for LH
and no change for WTW. Keep both conflicts in the original
comparison and retain the previously [separate quarterly
exception](us-periodic-fiscal-check-results-20261228.md).

| Issuer and SEC original | Filed | Visible year | Hidden fiscal year | Current / prior year-end phrases |
| --- | --- | ---: | ---: | ---: |
| [LH 2022](https://www.sec.gov/Archives/edgar/data/920148/000092014823000017/lh-20221231.htm) | 2023-02-28 | 2022 | 2021 | 82 / 13 |
| [LH 2023](https://www.sec.gov/Archives/edgar/data/920148/000092014824000014/lh-20231231.htm) | 2024-02-26 | 2023 | 2023 | 73 / 22 |
| [WTW 2022](https://www.sec.gov/Archives/edgar/data/1140536/000095017023004303/wtw-20221231.htm) | 2023-02-24 | 2022 | 2021 | 154 / 38 |
| [WTW 2023](https://www.sec.gov/Archives/edgar/data/1140536/000095017024018575/wtw-20231231.htm) | 2024-02-22 | 2023 | 2021 | 144 / 31 |

The [original-filing review](us-periodic-annual-conflicts-plan-20261228.md)
reopened four verified archived responses. Each gives a
January 1 through December 31 context for the identified
issuer, a December 31 period end, FY designation and
an original 10-K. The annual box is marked and the
transition box unmarked on all four. No tested change
language was identified after the first 1,200 normalized
cover characters. Phrase counts measure visible text,
including repeated headings. They do not prove a fiscal
classification on their own.

Each issuer has 12 periodic filings in the reviewed
2022-2024 archive. Eight precede its 2024 annual filing,
including three quarterlies between the two annuals.
Three follow it. Keep those later reports out of earlier
decisions. All three annual ends in each issuer history
are December 31. Preserve the printed and structured
fields separately. There is no change to a model,
similarity threshold, trial count or holdout.

## Replay

Run [the annual reader](../../scripts/report_sec_periodic_annual_conflicts.py)
in Windows Conda deepstock. This rechecks the original
quarterly exception as well. No requests are issued.

```bash
python -B -m scripts.report_sec_periodic_annual_conflicts --save
```

SHA-256 `e49861aa6f23b77a046127c98bbb86602125c049389e6777c68619cffc4ce6ac`.
