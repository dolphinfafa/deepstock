# Candidate intervals for the 2,112 disputed development dates

December 28, 2026 in China. **1,772 dates have a complete
candidate interval set, including 1,336 based only on the
separate calendar**. This is a diagnostic table. All
2,112 openings remain withheld, including the 340 dates
without a candidate. The 878 existing controls reproduced
their original delays. No sealed data were read.

## Source and coverage

The [rules](cn-monthly-halt-candidates-plan-20261228.md)
preserve original times, attributed notices, dated issuer
evidence and the [new multiple-interval comparisons](cn-monthly-halt-corroboration-results-20261228.md).
An attributed report is a dated text-layer match. Daily
totals agreeing cannot establish a feasible opening.

| Evidence category | All disputes | Monthly calendar | Month-end or first session |
| --- | ---: | ---: | ---: |
| Calendar only | 1,336 | 178 | 39 |
| Dated issuer first hour | 379 | 49 | 12 |
| Attributed exchange reproduction | 26 | 15 | 2 |
| Multiple daily intervals plus calendar | 30 | 0 | 0 |
| Daily and unsigned reproduction | 1 | 0 | 0 |
| **Any complete candidate** | **1,772** | **242** | **53** |
| Duration only | 240 | 31 | 5 |
| Heading only | 48 | 23 | 5 |
| Other incomplete time | 46 | 9 | 3 |
| Conflicting intervals | 2 | 2 | 0 |
| Conflicting memo labels | 2 | 0 | 0 |
| Open end | 2 | 0 | 0 |
| **No complete candidate** | **340** | **65** | **13** |

Of the 101 originally ambiguous timing cases, 87 have
candidates. Of the 2,011 with an untimed suspension and
quote, 1,685 have candidates. Keep the [600455 disagreement](cn-monthly-minute-clocks-results-20261228.md)
and [002703 discrepancy](cn-monthly-halt-validation-results-20261228.md).
For 600860 and 002619 an issuer-hour observation does
not erase contradictory memo evidence. Those two are
excluded from the previous count of 381 issuer hours.

| Group | Cases | Complete candidate | Starts in opening minute | Matching full quantity among candidates |
| --- | ---: | ---: | ---: | ---: |
| Cutoff | 35 | 28 | 26 | 23 |
| First session | 31 | 25 | 22 | 18 |
| Sessions two to five | 241 | 189 | 169 | 127 |
| All monthly | 307 | 242 | 217 | 168 |
| Mature at cutoff | 288 | 226 | 211 | 157 |

Among 242 monthly candidates another 46 grids are
partial and 28 differ. Begin the next source check with
the seven month-end and six first-session exceptions.
The review table is retrospective and must stay outside
the signal and execution readers.

## Offline lookup

In server Conda deepstock use [the verifier](../../scripts/report_cn_monthly_halt_candidates.py).
The full command requires the preceding corroboration.
The second returns a single diagnostic record with source
hashes. Times use seconds after local midnight. Candidate
boundaries have minute resolution. A missing result
carries no approval.

```bash
python -B -m scripts.report_cn_monthly_halt_candidates --save
python -B -m scripts.report_cn_monthly_halt_candidates --symbol 002703.SZ --day 20121102
```

SHA-256 `5bd5a290bec02726b63c51b7f3b57f582c65837a77dfdcb96b7f397e1461e129`.
