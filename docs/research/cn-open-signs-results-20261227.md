# Checking C1 earnings sign differences against original statements

December 27, 2026 in China. **One of 55 period pairs has complete
table evidence under its own test with a common printed legal name
and direct issuer evidence on both reports.** This is a comparison
of two releases, covering three observations of 600095.SH. It does
not verify the intervening annual. None of the 31 pairs requiring
four roles passed all checks. No later comparison replaces an
earlier amount. No trailing earnings, activity inputs, eligibility
masks or coverage decisions changed.

## Population and standards

Reproduce [the selection](cn-open-signs-plan-20261227.md) from
the [prior reconciliation](cn-activity-components-results-20261227.md).
Of 19,068 comparative observations, keep 143 unresolved and
separate 18,925 known differences. In 504 cases, substituting the
later comparison for the earlier interim would reverse the sign
of the trailing calculation. This substitution is a diagnostic only.
The 224 open cases span 55 pairs on 45 issuers. Of the 224,
185 had an original normal flag and a quote. No issuer selection
or decision uses the subsequent sign.

| Original evidence standard | All different | Open | Changes of trailing sign | Open sign changes | Pairs | Issuers | Originally normal and quoted in last set |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Four roles | 17,432 | 8,005 | 309 | 127 | 31 | 26 | 123 |
| Linked reports with opposite interim signs | 1,493 | 640 | 195 | 97 | 24 | 20 | 62 |

On the first line require earlier interim, intervening annual, current
interim and later comparison. On the second require the earlier
interim plus the current and comparative pair in one current report.
For both, the full report on its own date must be unique, visible
strictly before the cutoff and unmarked. Flag multiple visible
versions, nonstandard types and differing issuer names or preparers.
Retain all earlier scope and before-column objections. A directly
coded report is distinct from an earlier corroborating name. The
latter must have been present strictly before this release and may
not use a chain of undated names.

## Read the table before testing its amounts

The [collecting hosts](../../scripts/report_cn_sign_readings.py)
verified 139 original PDFs, including 12 on the server and 127
on the quantitative computer. Two text readers processed 9,819
pages. Check positioned glyphs and text runs on 311 selected
pages. Require matching signed columns, row ownership, units and
the identity of net income with parent plus minority in each
column. No inference of zero for an empty line. The
[table reader](../../scripts/cn_sign_tables.py) handles the 33
September reports with both a single-quarter and a cumulative
consolidated caption separately. Only the cumulative pair can
supply the trailing calculation.

Fifty-seven tables reconciled at the displayed fen, including
12 under the first rules, nine with an extended caption, and
36 with the two-column procedure. Across all routes, 20 were
explicit split September statements, 22 had an interval on the
table and 15 relied on the cover for the report period. Withhold
that last set. An exact calculation is insufficient if identity,
a prior version or the direction of an adjustment is uncertain.

| Signed field uses | Required | Unique dated source | Both readings | Positioned table only | Common text only | Neither |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Four roles | 508 | 496 | 139 | 49 | 151 | 169 |
| Linked reports | 291 | 270 | 71 | 47 | 48 | 125 |

Both means a common text reading and an independent positioned
table confirm the requested signed value. Each method requires
both native readers. Count each role at every cutoff including
both uses of a current report. Neither includes 33 role uses
with no unique dated source. These are readings before identity
and other restrictions.

| Result of this independent review | Four roles, months / pairs | Linked reports, months / pairs |
| --- | ---: | ---: |
| One or more positioned amounts unavailable | 111 / 28 | 75 / 19 |
| All numbers read, additional objections | 16 / 3 | 14 / 3 |
| Different printed names alone | 0 / 0 | 5 / 1 |
| Same name and direct identification | 0 / 0 | 3 / 1 |

In the four-role group the three fully read pairs are 000408.SZ,
000795.SZ and 600629.SH. The first two have identity and period
objections. The last retains the preparer and unconfirmed
before-column objections. Among linked cases the five different-name
months relate to [600072 in 2016](https://static.cninfo.com.cn/finalpage/2016-10-31/1202806532.PDF#page=17)
and [2017](https://static.cninfo.com.cn/finalpage/2017-10-31/1204098266.PDF#page=15).
Both print the requested code. Neither native reading of the later
document reproduced the full earlier cover name. Do not infer the
same reporting perimeter. At 600444.SH the earlier reading needs
stronger code evidence. Two additional pairs at 002373.SZ have
identity, presentation or publication objections.

## Two explicit adjustments

The [separate check](../../scripts/report_cn_sign_restatements.py)
takes the column order from the printed headings. It verifies exact
ownership, signed cents, page boundaries, the displayed percentage
changes and both figures from the consolidated table before
comparing the unadjusted column to the earlier original.

- **600095.SH, August through October 2020.** The
  [2020 interim report, pages 5 and 6](https://static.cninfo.com.cn/finalpage/2020-08-29/1208325347.PDF#page=5)
  prints adjusted then original. Its note discusses a combination
  under common control. The original agrees with the
  [2019 consolidated statement, page 30](https://static.cninfo.com.cn/finalpage/2019-08-31/1206868406.PDF#page=30).
  Current and adjusted agree with page 50 of the later report.
  The original and adjusted have opposite signs. Keep both dates.
  Even common cover names do not establish identical consolidation.
- **002228.SZ, November 2019 through April 2020.** The
  [2019 Q3 report, page 3](https://static.cninfo.com.cn/finalpage/2019-10-31/1207046521.PDF#page=3)
  identifies an accounting error correction and gives original
  then adjusted, for both quarter and year to date. The cumulative
  current and adjusted amounts agree with page 23. The earlier
  amount agrees with the [2018 scan](https://static.cninfo.com.cn/finalpage/2018-10-29/1205545626.PDF#page=3).
  Two retained OCR settings located the same figure on pages 3
  and 25. Visual inspection of the cover, summary, page 24
  cumulative heading and page 25 owner row confirms the placement.
  Both displayed earnings allocations on page 25 balance.
  Preserve this as a separate observation. The scan lacks two
  readable native text layers, the 2019 document needs issuer
  corroboration, and the annual lacks a verified positioned table.

The original comparison cohorts stay fixed. Do not add findings
from different replays together. Continue with
[the other same-period additions](cn-other-additions-plan-20261227.md).

## Reproduction

Run in Conda `deepstock` with the existing pinned PDF libraries.
Use [selection](../../scripts/report_cn_sign_files.py) with
`--save --rebuild` on the server. Use the reader with `dispatch`
to write the two public manifest packets, then `server` and
`quantitative` on the respective original hosts. Check both
restatements on the quantitative computer. Verify the returned
digest-only records on the server before running
[controls](../../scripts/report_cn_sign_controls.py). Use
`--save` for content-addressed evidence. Raw documents, OCR,
text, glyphs and supplier rows stay on the original computers.
Preserve the 12 GiB reserve. This work uses no network retrieval.

| Evidence | SHA-256 |
| --- | --- |
| Selection | `30513b4de3ba7565cc53baa78c828bfd56c63bdc9c1f4f17129583cb028cb3d8` |
| Server | `5db9dce254e87a1f7b5e8353d90b097cfd1a31f8bd783d4bdb641d30d6e87b9f` |
| Quantitative | `ac3cba680a78d793fac2bdbe650c7a2b114c6d1311a59e6857c32fb2b5d44e95` |
| Adjustments | `f4aa705e3ddaf602752b2be50b0c8245e46566fa35ab1ac8f4c622a0803199fb` |
| Scan controls | `efc25918f0953bf94d79871e16bd7e010448443c2dabb75bc6d0592965d8d87a` |
| Dated comparison | `f0561d4e28076d8348b7eb0bcbfa49c6fc50ef55894f044008de8cfa545fcdc2` |
