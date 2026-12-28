# All 21 one-sided periodic comparisons now have both originals

December 28, 2026 in China. **21 additional fiscal matches**
bring the count from 33 to 54 across the 59 additional
comparisons with at least one originally held document.
Eight of the 21 have both linked sections in both periods.
In total 22 of 59 meet the stricter combined test, all
annual. Keep the [initial 38](us-periodic-reused-pairs-results-20261228.md)
and the new 21 separate from the results-linked sample.

## Collection and completeness

The [frozen order](us-periodic-one-sided-plan-20261228.md)
uses only one missing original per comparison. The
[prior receipt stores](us-periodic-receipt-inventory-results-20261228.md)
had no extra matches. The quantitative computer used
the existing declared SEC client and [fair access](https://www.sec.gov/about/developer-resources)
checks. Regular SEC tasks were idle. The separate archive
contains 21 attempts, 21 original responses and 21 distinct
verified receipts, observed from 05:47:37 through 05:49:03
UTC. There was no redirect, retry or new service.

- One current annual passed the first stage. The next
  two added one earlier annual and one earlier quarterly.
  All three matched. The last stage added 18 originals.
  The total includes 14 current annuals, four earlier
  annuals and three earlier quarterlies.
- The 42 originals cover 21 issuers and eight months on
  the first possible filing calendar. All have a single
  registrant and common duration facts on both sides.
  All 21 agree under the original fiscal test. The
  original acceptance and later receipt stay distinct.

| Additional comparisons just completed | Pairs | Both sections long | Linked MD&A | Linked risk | Both linked |
| --- | ---: | ---: | ---: | ---: | ---: |
| Annual | 18 | 16 | 9 | 11 | 8 |
| Quarterly | 3 | 2 | 2 | 0 | 0 |
| Total | 21 | 18 | 11 | 11 | 8 |

Adding these 21 to the 219 pre-existing pairs gives
240 of the 683 metadata pairs with both originals.
The 443 pairs that lacked both files were outside scope.
The two further missing originals without a comparator
were also outside scope. Receipt-selected annual examples
are insufficient to establish quarterly coverage or a
historical trading signal. No model, price or return was
examined. The two earlier fiscal conflicts remain open.

## Offline verification

Run the [counterpart verifier](../../scripts/capture_sec_periodic_one_sided.py)
in Windows Conda deepstock with the original stores.
All three commands check archived responses offline.

```bash
python -B -m scripts.capture_sec_periodic_one_sided --stage 1 --save
python -B -m scripts.capture_sec_periodic_one_sided --stage 2 --save
python -B -m scripts.capture_sec_periodic_one_sided --stage 3 --save
```

| Scope | SHA-256 |
| --- | --- |
| Queue | `bfcfb6b25a933508db953b29bb1616413bbc1280629c6a5f671596d6c8c76c87` |
| First | `25a05de0fcd90691478b2a5de359ce49330919241763ef16c5ffe554d6723555` |
| Three | `527104ac83314c86e6b219d3d7a041a0cbe2410cc917334e028e8fb651b2ca84` |
| All | `865f81413806784b242f63f86d7ed3dc2ab15b7af50e947c1748f6f2864a4257` |
