# How far back the operating SEC amendments refer

December 28, 2026 in China. Of the 36 missing links beyond
the [nine reviewed amendments](us-live-filing-checks-results-20261228.md),
**32** have explicit, open filing dates before the first index.
Three cite no explicit filing date under the reviewed distinction.
One refers to a closed EDGAR day. A further 20 prior filing days
at startup could cover all cited dates of 11 of the 36. Even
252 could address the dates of at most 32. Neither figure counts
new links or known historical delivery.

## Evidence

Under the [lookback plan](us-live-lookback-plan-20261228.md)
verify the original 45 primary amendments and observed clocks.
The seven linked forms include six with an explicit filing date
in the window and five with a path to the recorded accession.
The union covers all seven. Two of the 38 unlinked amendments
refer to three in-window originals. Their report periods differ.
Of the other 36, 33 cite 34 earlier dates including one pair.
The dates cover 27 distinct calendar days, 26 valid EDGAR days
and 34 different issuer-date combinations. Two of these 36
also contain SEC archive paths. A link can point to an exhibit.

The original references extend up to 301 calendar days before
December 4 and 305 before their respective filing dates. The
largest corresponding open-day distances are 207 and 209.
The closed date never rolls to another date. Preserve all four
forms without explicit dates, including one observed link.
The business-day clock uses the frozen EDGAR calendar.

## Scope of a longer lookback

Startup retains every in-window day and adds the stated number
of earlier EDGAR business days. Rolling instead measures from
each amendment's filed date, with distance zero for the same
day. The first four count columns refer to 36 forms. The final
two include the two other unresolved forms. An amendment must
have a cited filing date to be counted. All requires coverage
of every explicit filing reference on that form.

| Earlier filing days | Startup any | Startup all | Rolling any | Rolling all | Startup all of 38 | Rolling all of 38 |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0 | 0 | 0 | 0 | 0 | 2 | 0 |
| 3 | 2 | 2 | 0 | 0 | 4 | 1 |
| 5 | 3 | 3 | 0 | 0 | 5 | 1 |
| 10 | 7 | 6 | 2 | 2 | 8 | 4 |
| 20 | 12 | 11 | 9 | 8 | 13 | 10 |
| 40 | 21 | 21 | 21 | 21 | 23 | 23 |
| 60 | 24 | 24 | 23 | 23 | 26 | 25 |
| 120 | 30 | 30 | 30 | 30 | 32 | 32 |
| 252 | 32 | 32 | 32 | 32 | 34 | 34 |

This retrospective date inventory cannot determine the right
production setting. In particular the three-day grouping rule
for original filings serves a different purpose. No change to
that rule, to the seven links, or to the 38 unresolved records.
No earlier filing was requested, no strategy data opened, and
no new trial or history was produced.

## Reproduction

In Conda deepstock run the [offline reader](../../scripts/report_us_pilot_lookback.py)
on the quantitative computer. It verifies the original annotated
documents, references and frozen header and link snapshots before
producing the aggregate report.

```bash
python -B -m scripts.report_us_pilot_lookback --save
```

The local result has SHA-256
`104b7988851ce8d1f59c58970f21113bbe170d8ead8d2f3753e20fdaf4814880`.
Keep the [development exhibit work](us-departure-exhibits-plan-20261228.md)
separate.
