# Dated components in the remaining 2,027 C1 additions

December 28, 2026 in China. **1,956 calculations have the same
signed amounts in the added positions both on the provider date
and in the last version visible by the cutoff.** These
are partial checks. The earlier public reading register has at
least one missing same-date reading for an existing position in
every one of the 2,027 calculations. In 1,436 there are now enough
archived files and directory spans to attempt a full comparison.

## Reconciliation

Follow the [locked selection](cn-other-additions-plan-20261227.md).
Replay the original 253,720 issuer-month calendar and signed cents,
including the [prior release stream](cn-dated-repairs-results-20261227.md).
Of 5,721 additional complete calculations using the original fiscal
period, 3,694 are in the earlier component review. The other 2,027
involve 195 issuers. Of those observations 1,575 had a quote and
the original normal flag. Keep all 2,027 regardless of those flags.

There are 6,081 uses of 1,326 distinct issuer, fiscal period and
publication keys. Verify the same amount on every reuse. All existing
4,031 positions preserve the original type 1 amount and stamp. The
2,050 added positions use the supplemental type 5 source, including
1,954 annual and 96 prior interim positions. There are 1,931 months
with only the annual missing, 73 with only the interim missing and
23 with both missing. Keep type 4 comparatives separate.

| Previously identified group | Months | Normal with quote | Match on date | Match latest | Match both | Both without a previous or cancelled marker |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Same amount, later copy | 826 | 651 | 823 | 826 | 823 | 308 |
| Later comparative warning | 420 | 360 | 420 | 420 | 420 | 420 |
| Other | 781 | 564 | 744 | 714 | 713 | 15 |
| All | 2,027 | 1,575 | 1,987 | 1,960 | 1,956 | 743 |
| Normal with quote, included above | 1,575 | 1,575 | 1,552 | 1,540 | 1,540 | 609 |

Match every added position within a month, with a single readable
copy at each required date. "Latest" means the final visible
publication, strictly before the cutoff. Keep an unreadable final
publication unresolved. Never infer that an earlier amount was
available because of a match to a later one. A marker observed today
cannot establish the historical time at which a withdrawal was known.

- **000030.SZ** accounts for three uses of the April 27, 2011 annual
  that agree only with the July 21 update. Even the 826 in the first
  row therefore fail as a uniform group. Two other uses on 002715.SZ
  have an existing interim observation dated June 10, 2017 that
  differs from the April 30, 2016 original. Keep the date mismatch.
- Among the 420 comparative warnings, 398 concern an existing
  position and 22 an added one. The signed counterfactual changes
  direction in 27. Thirteen already occur in the
  [open sign review](cn-open-signs-results-20261227.md), including
  ten with the original normal flag and a quote. One additional
  overlap comes from the other group. No additional sign cases can
  be inferred from the sum of these groups.
- In the 804 added positions of the other group, 767 agree on date.
  Twelve uses have two same-day versions on 000820.SZ. Twenty on
  600036.SH and 601186.SH lack precision for a cents match. One on
  000587.SZ is dated May 1, 2020 against an April 30 cancelled report.
  Four on 002669.SZ have listing material on April 13, 2012 without
  a matched interim. Thirty-one differ from the final visible amount.
  Keep original, modified, ambiguous and superseded copies.

## Inventory before any new request

Check the four earlier indexes and 1,784 archived directory pages
within the development window. Of 1,358 grouped searches, discard
a truncated April 30, 2016 day and a search on April 28, 2020 whose
total changed between pages. This preserves all 5,162 distinct PDF
paths with matching issuer metadata. Match one organization per
issuer. Classify titles separately for each relevant period. Keep
excerpts, listings, financial statements, notices and other related
records as leads. Restrict the following counts to full periodic
report titles. Only continuous, issuer-specific unfiltered or
appropriate category spans count as a completed directory search.
This does not prove the absence of filings under other categories.

| Distinct dated positions | No same-date full report | One | Two |
| --- | ---: | ---: | ---: |
| Added, 282 | 2 | 279 | 1 |
| Existing, 1,044 | 181 | 854 | 9 |

Of 1,351 full reports across all visible versions, 913 are unmarked,
265 cancelled, 164 revised and nine otherwise qualified. Of 1,750
verified PDF receipts in the wider inventory, 1,254 are full reports,
1,130 on the server and 124 on the quantitative computer. All 281
same-day full reports for added positions are retained. Across all
positions 85 same-day files and 12 other versions remain absent.
Their aggregate directory size is 94,487 KB. These 97 documents
are distinct from the 97 remaining non-annual calculation gaps.

| All three positions together | Months | Same-date unique | Three originals held | All visible reports held plus continuous directory coverage |
| --- | ---: | ---: | ---: | ---: |
| Same amount | 826 | 800 | 800 | 800 |
| Comparative | 420 | 408 | 408 | 408 |
| Other | 781 | 335 | 243 | 228 |
| All | 2,027 | 1,543 | 1,451 | 1,436 |
| Normal with quote | 1,575 | 1,230 | 1,179 | 1,164 |

There are 1,544 months with continuous spans. Separately, 394
months have one unmarked report per position across available
versions, irrespective of span. Neither title nor file possession
certifies a value. [Complete missing directory spans](cn-other-directory-plan-20261228.md)
before deciding what additional evidence is needed. Retain the
143 missing annuals and 97 other gaps, including all 37 newly
observed gaps. No scores, market outcomes, replacements, changes
to either admission or access to sealed data.

## Reproduction

Under Conda `deepstock`, run [dated positions](../../scripts/report_cn_other_additions.py)
with `--save --rebuild` on the server. Use
[archived sources](../../scripts/report_cn_other_sources.py)
with `request --save` and carry only the public path manifest to
the quantitative computer. Run `server --save` and
`quantitative --save` on the original hosts. Return only the
receipt manifest for `reconcile --save` on the server.
All new registers are immutable research outputs.

| Evidence | SHA-256 |
| --- | --- |
| Dated positions | `6104896b0739dcb3f638f2b01bdc153bef4234a40fe040da572181ebfa23724e` |
| Public paths | `17818a9691182838fb11d23a4bf7fb2e9084365e4b71e8c824dcd0bbb464666b` |
| Server receipts | `cd71505631e9ab6285c890a7b18c8261bf13b55110163aedf4cadeb2dbfdf835` |
| Quantitative receipts | `1cdfa0adc56666e8961a29c6f6327a19ef2cb099a913538f00840394d23db0ad` |
| Directory and timing | `b4be0ba097bd2e26d85410a955993337a353947f60464cd778e2d4ee022d9855` |
