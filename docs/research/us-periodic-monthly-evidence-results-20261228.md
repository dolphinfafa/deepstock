# Periodic text coverage at the month-end filing bound

December 28, 2026 in China. **19 of 118** single-registrant
fiscal matches with a same-month filing bound have linked,
sufficiently long MD&A and risk passages on both sides.
Sixteen of those 19 are annual pairs. The result describes
the retained 8-K sample. It cannot measure the full set of
periodic filings or show that a file arrived on time.

## Rebuild

The [prespecified replay](us-periodic-monthly-evidence-plan-20261228.md)
verified all 364 originals, recomputed text and navigation,
then checked every fiscal pair, the 56 cited annual records
and the [2024 monthly calendar](us-periodic-monthly-calendar-results-20261228.md).
The original 200 entries have 181 pairs. Of 132 pairs by
09:00 Eastern on the last exchange session of the results
month, 13 have multiple registrants and one conflicts with
the expected fiscal step. Retain all exclusions.

| Group | Pairs | Issuers | MD&A linked | Risk linked | Both long | Both linked | Unchanged risk wording on either side |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| All pairs | 181 | 155 | 67 | 35 | 52 | 23 | 85 |
| Same month before issuer and fiscal checks | 132 | 120 | 53 | 27 | 37 | 19 | 66 |
| Same month after both checks | 118 | 109 | 49 | 26 | 35 | 19 | 55 |
| Of which 10-Q | 91 | 85 | 30 | 6 | 10 | 3 | 55 |
| Of which 10-K | 27 | 27 | 19 | 20 | 25 | 16 | 0 |
| Later month after both checks | 47 | 44 | 13 | 8 | 15 | 4 | 17 |

Within the 118, nine issuers repeat across months. No issuer
repeats within a month. The 19 linked pairs represent 18
issuers and six months. Same-month counts from January through
December are 5, 18, 0, 15, 16, 1, 17, 18, 2, 9, 16, 1.
All 55 unchanged risk observations are quarterly pairs.
A missing section is not a finding of unchanged content.

The same-month fiscal matches include 39 cited cases,
38 with printed evidence, 23 mapped and 16 with combined
annual support. Twelve of the 16 have linked MD&A. None
has long risk sections on both interim reports. Preserve
the distinction between a cited annual and direct text.
No local receipt was on time. Check the separate roster
of periodic filings before any inference about coverage.

## Offline replay

On the quantitative computer in Conda deepstock use
[the reader](../../scripts/report_sec_periodic_monthly_evidence.py).
Omitting `--rebuild` checks the retained inputs and
original receipt hashes without remeasuring the sections.

```bash
python -B -m scripts.report_sec_periodic_monthly_evidence --rebuild --save
```

SHA-256 `533c7459c4ae74923060db909c4df18e9f21265333df50094f4c2d2228257010`.
No similarity, market outcome, score or admission was tested.
