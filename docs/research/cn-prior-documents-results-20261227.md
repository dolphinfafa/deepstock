# C1 evidence for earlier and later interim amounts

December 27, 2026. **The earlier filing and the subsequent comparison
both have documentary support in 853 issuer-months with opposite
signs.** For 157 of these uses, a single later row prints the earlier
amount and the new comparison together. The other 696 have the
comparison without the earlier column. These are checks of disclosures
on their respective dates. Applying the later value to an earlier
decision would introduce information from the future.

The [source register](cn-prior-sources-20261227.md) has 19,068 flagged
uses. This [fixed subsample](cn-prior-documents-plan-20261227.md)
covers all 409 opposite-sign and 41 ambiguous pairs, 225 historical
issuers and 1,636 uses. An observation here is an issuer at a
monthly cutoff. The same paper can enter several observations. No
inference about all 5,281 pairs follows from this deliberately
difficult sample.

## Two readers and a dated issuer check

The [directory](cn-prior-directory-20261227.md) covers 877
issuer-periods. Keep 926 full originals and five additional
audit or corrective documents in separate categories. The server
reused 48 originals with 2,550 pages and the quantitative computer
captured 883 with 47,767 pages. Together these are 1,164,238,594
bytes. Files remain on the respective hosts. Cross-host checks use
page positions, captions, fiscal dates and signed amount digests.

- The two readers are PDFium through pypdfium2 5.16.1 and pypdf
  7.4.2. They run from a private project directory under the
  deepstock Conda environment. No scheduled environment was changed.
  Preserve the original reading and a separate in-memory expansion
  of a legacy filter in four documents with 164 failed pages.
  The expansion recovers 12 additional observations. No PDF was
  rewritten.
- Across the 926 reports, 760 have an accepted field in the first
  reader, 748 in the second and 747 have an identical page and
  field in both. Of these, 740 include a comparative amount and
  103 have three amounts. A conflicting eligible value anywhere
  in the report blocks automatic use. A single-quarter number
  cannot establish a half-year or nine-month cumulative amount.
- The initial issuer test identifies the code in 555 reports
  directly and 95 through a separate earlier paper. Of the remainder,
  226 have names alone, 20 uncertain names, 21 uncertain periods
  and nine conflicts. The five audit and corrective documents are
  contextual evidence only.

## Exact original dates

Require distinct earlier and current evidence. The earlier printed
value must match its own dated release. The current and later
comparative must share a row and their dated report. If a separate
before column exists, require it to agree with the earlier filing.
Preserve every visible revision and reject ties, warnings on a
cancelled original and ambiguous fields. Keep all observations
with a publication on the cutoff outside the search for that date.

| Test for a changed comparison | Issuer-months | Pairs passing at every observed cutoff | Mixed pairs |
| --- | ---: | ---: | ---: |
| Amounts and dates before issuer confirmation | 992 | 278 | 1 |
| Initial two-reader pass with issuer confirmation | 541 | 164 | 1 |
| With separate legacy reader pass | 553 | 167 | 1 |
| With supplementary earlier issuer evidence | 853 | 240 | 1 |
| Of these, direct codes on both papers | 426 | 142 | 1 |
| Of these 853, same printed legal name | 385 | 106 | 0 |
| Of these 853, explicit before and after | 157 | 53 | 0 |
| Same legal name and both columns | 108 | 36 | 0 |

The first row includes 990 opposite-sign and two ambiguous uses.
The 853 with issuer confirmation all concern opposite signs. Another
five uses in two ambiguous pairs show a candidate equal to the
earlier amount. They remain separate. Among the 853, 832 have no
later version visible for either term. Choosing a latest copy
would produce 30 additional matches outside the dated result.
Six observations involve different current and comparative release
dates. Same-day ties affect 39 observations and a cancelled version
appears in the visible history of 110. These categories overlap.

## Earlier issuer evidence

The [separate search](cn-prior-residuals-plan-20261227.md) used 108
additional historical directory pages with 1,109 entries. Of 697
candidate filings, read 361 additional summaries and 113 verified
earlier copies. Leave the remaining 223 full reports unclaimed.
The first ten pages at most give 3,408 pages across 474 documents,
455 with direct confirmation. Require both readers to identify
the code, legal name, role and period. Use the same historical
organization, an earlier period and a publication strictly earlier
by at most 550 days. Exclude support from inferred identities.

Among the 226 initial name-only cases, 55 gain support from both
a summary and a full filing, 122 from a summary alone. Reject 19
marked subjects and keep 30 unresolved. At least one conflict
appears for 58, a candidate blocked by a warning for 49 and an
unread candidate for 181. One warning blocks the corresponding
period even when another paper agrees. A different eligible
period can still provide direct evidence. The new evidence adds
300 uses from 73 pairs. Of these, 245 depend on summary-only
support. A confirmed historical issuer code does not establish
unchanged business scope.

## Two conflicts seen in the originals

- In the [March 2012 filing of 600698](https://static.cninfo.com.cn/finalpage/2012-04-27/60922159.PDF#page=3),
  the summary on page 3 reports CNY 8,681,771.92 and the statement
  on page 12 reports CNY 8,671,681.11. Agreement of the provider
  with the summary cannot resolve the discrepancy.
- The [June 2013 filing of 002002](https://static.cninfo.com.cn/finalpage/2013-08-27/62999588.PDF#page=7)
  has CNY 8,980,563.54 on pages 7 and 36 and a different presentation
  on page 17 with CNY -10,398,233.24 before the merger. The positive
  value also occurs under a different earnings caption. A text match
  alone would lose the distinction.

Each case affects two uses. See the [annual review](cn-prior-annual-results-20261227.md)
for the independent check of the intervening year and the
[remaining comparisons](cn-prior-residuals-results-20261227.md)
for the scaled and multi-column cases. No evidence here authorizes
a preferred flag, restatement, portfolio input, return calculation
or access to sealed observations.

## Reproduction

Use [the original readings](../../scripts/report_cn_prior_readings.py)
on the collecting hosts and [the date join](../../scripts/report_cn_prior_matches.py)
on the server. Verify the [earlier covers](../../scripts/report_cn_prior_covers.py)
independently before running [the issuer join](../../scripts/report_cn_prior_links.py).
The following SHA-256 values identify the uncompressed evidence.

| Evidence | SHA-256 |
| --- | --- |
| Server interim readings | `9914b9c5114199a3f1648a8473edcd98c1ca2c95631f28e25a746504abf4d88c` |
| Quantitative interim readings | `5fbd0a26fdbd57c1175a94085fe6970d95bdc58f9ee0f8d41668468af1c1deca` |
| First dated join | `7fcae45e1e4c6f1b6c20f198714a3c6ce2f8355811e3ba481e472c26d9138d0f` |
| Legacy supplement | `9db14dc1418bb8d4da55524f33eff058fa8b1d55f326b1f536c52ff7a2a39758` |
| Server earlier covers | `edc20df10b38c16d2f671825744c87917376760e3e4cb0bdd7710bfefb5fe7e9` |
| Quantitative earlier covers | `390163a7c5f75048d1acee28636fde9a28728e574e2be20e023379398e68f526` |
| Dated join with earlier covers | `69097df58192b8488b069705ffda6f23596378359d8f22870e47f267e00f1c8e` |
