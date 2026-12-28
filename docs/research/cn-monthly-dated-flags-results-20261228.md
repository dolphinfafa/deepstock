# Exact calendar exceptions for the 108 C1 month-ends

December 28, 2026 in China. **19** ordinary quoted
issuer-months have an issue at the cutoff, and **72**
have at least one in the subsequent five sessions.
The latter contain 79 issue days. One share record
persists over all five and three issuer-months have two
disputed dates. No classification from a later day is
returned by the cutoff reader.

The [design](cn-monthly-dated-flags-plan-20261228.md)
reconciled 253,720 issuer-months and 1,522,320 dated
slots with the earlier 39,003 marked combinations and
the [625 separate source questions](cn-monthly-source-register-results-20261228.md).
There were no changes to either population. This uses
historical diagnostic flags. It establishes no actual
investor receipt or trading decision.

## Dates and overlaps

| Population | Dated flags on distinct issuer-days | Affected months | Issue days | Months with issues | Unknown status | Band | Trading dispute | Delay | Halt | Listing gap | Shares | Off |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Cutoff | 14,026 | 14,026 | 757 | 757 | 8 | 3 | 31 | 22 | 13,251 | 715 | 1 | 0 |
| Subsequent | 69,860 | 16,798 | 3,831 | 973 | 12 | 6 | 257 | 67 | 65,936 | 3,557 | 5 | 27 |
| Cutoff, ordinary quoted | 35 | 35 | 19 | 19 | 0 | 2 | 16 | 17 | 0 | 0 | 1 | 0 |
| Subsequent, ordinary quoted | 7,383 | 3,264 | 79 | 72 | 10 | 0 | 64 | 50 | 7,240 | 0 | 5 | 14 |

The last two groups use status and quote at the cutoff.
Issue days include unknown status, recorded band conflicts,
disputes, listing gaps or inconsistent shares. Other flags
remain visible. Five current and seven subsequent issuer-days
carry multiple labels. The following five sessions contain
748, 825, 763, 753 and 742 issue days in order. All 288
mature disputes match their original dates.

The eight [month-end status cases](cn-risk-publication-results-20261227.md)
remain open. All ten subsequent cases following an ordinary
quoted cutoff have normal secondary flags on the preceding,
same and following dates. Seven concern an abbreviation,
two a name vote and one a decision or proposal. Only
000936.SZ on January 5, 2012 has a directory time outside
midnight or its next second, at 06:30 local. Seven of the
ten share their timestamp with at least one other entry
in the issuer's reviewed window. No time proves delivery.
The other two later cases are 600392.SH on May 2, 2012
and 600339.SH on February 8, 2017. Keep them separate.

## Server replay

Use [the reader](../../scripts/report_cn_monthly_dated_flags.py)
offline in Conda deepstock. Its optional lookup reads
only the cutoff file. Null means no matching exception
in this table, including keys outside this population.
It does not mean approved, listed or tradable. The later
file is for retrospective review alone.

```bash
python -B -m scripts.report_cn_monthly_dated_flags --save
python -B -m scripts.report_cn_monthly_dated_flags --symbol 000688.SZ --cutoff 20130426
```

- Cutoff file `50cf8573f0d43ce19cd46dc659403d9348e145b58d41b294988b6e32a4240255`
- Retrospective file `da7c575b531741c460a98553545ce4dc9373a78867c770062fda494dcf693794`
