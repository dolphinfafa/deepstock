# C1 comparative directory gaps and two large reports

December 27, 2026. These two checks leave the [12,141-file
register](cn-comparative-documents-plan-20261227.md) unchanged.
They do not revise a date, amount, historical signal or admission
result. The 4,831 pairs in this review are distinct from the
[earlier missing interim review](cn-missing-chronology-results-20261227.md).

## Directory evidence

The [registered date diagnostic](cn-comparative-supplement-plan-20261227.md)
keeps the original report date, day of every available public
version, listing date, month cutoff and component role.

| Status at cutoff | Company-periods | Companies | Company-months | Component uses |
| --- | ---: | ---: | ---: | ---: |
| Absent | 70 | 68 | 179 | 187 |
| A report exists without an exact publication date | 59 | 50 | 229 | 240 |

Six months have both conditions. The union is 402 months. Of the
missing periods, 64 have both dates before listing, two have only
the fiscal end before listing, and four are after listing. These
four have candidate titles with a missing or irregular year.
Only a separate source check can validate them. The conditional
map would affect 13 uses across seven months. Six would have
one exact title per component. The seventh still has an inexact
day on a different component.

Of 240 uses with inexact dates, all available releases precede
the assigned date in 221, follow it in seven and surround it in
12. The nearest release is two to seven days away on 34 uses
and farther on 206. The maximum is 390 days. Neither the nearest
release nor an equal value establishes publication on a missing
date. The 427 combined uses cover 121 issuer-days across 115
codes. Eight issuer-days involve two periods. Keep both uses
in any follow-up directory lookup.

## Two large reports

Repeated all 160 local OCR renderings under the [recorded
protocol](cn-comparative-large-plan-20261227.md) and verified the
same evidence. No OCR value enters an original register.

- **601860, FY2018**. The two native readers agree on the cover,
  issuer, period and signed parent earnings positions in note 46
  on page 144. Check the note units in RMB on page 120. The two
  exact amounts round to their displayed thousands on page 9,
  with neither at a rounding boundary. The four quarterly
  thousands on page 10 sum to the printed annual thousands.
  That sum differs from the exact note amount. Preserve both.
  On the six image-only pages 97-102 all 18 renderings returned
  text. Three identified an income statement, none confirmed a
  parent attribution. No consolidated cell is inferred.
- **601117, first half 2014**. Both native readers returned no
  text from 118 pages. Read all pages once, then 12 candidate
  pages at two additional scales. Pages 5 and 29 yielded the
  summary and consolidated parent row. One of three scales
  supported each of the summary, post-adjustment and current
  amounts. Two supported the prior column. None supported the
  pre-adjustment amount. Multiple scales of one OCR engine
  cannot establish independent agreement. Keep it unresolved.

## Repeatability and error handling

A malformed font mapping in the regular collection can yield
an unpaired UTF-16 surrogate. Preserve the escaped character
and original reader output, flag the page and verify a lossless
round trip. Do not replace a character or drop an affected page.
Unchanged readings retain their existing encoding and digests.
The first occurrence was on page 11 of document 61135174.
Keep the warning even if later processing reads the entire PDF.

Use the deepstock Conda environment and the host's existing PDF
reader versions. No fetch or new OCR is needed for replay.

| Host | Module | SHA-256 |
| --- | --- | --- |
| Linux | `scripts.cn_comparative_gaps` | `5532fccc5a188196754f2bbaac1b573b6dbdd29437926eea5b22ac70880ede41` |
| Quantitative | `scripts.report_cn_comparative_large` | `da078c5f5b1f9b40a4398744833c763c46d06e334c75bfc53935b2621067a390` |

Pass `--cache artifacts/takeover-20261224/filing-readers30/comparative`
and `--scans artifacts/takeover-20261224/filing-readers30/comparative-scan`
to the quantitative module. Keep the four proposed originals
in a separate archive once the regular collection is complete.
A correct title does not independently verify a signed amount.
