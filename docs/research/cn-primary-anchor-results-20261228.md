# C1 identity evidence for the original and newly legible cases

December 28, 2026 in China. **28 more issuer-months** have a
verified issuer on every required role. Of those, 27 were
originally normal quoted dates, 17 retain clear field evidence
and six additionally have sole unmarked versions. The preceding
52 complete cases all survive the extra checks. Keep the earlier
[amount evidence](cn-primary-evidence-results-20261228.md) and
both blocked admissions unchanged.

## Within the 679 primary cases

| Cumulative check | Previous | Now | Previous normal quoted | Now normal quoted |
| --- | ---: | ---: | ---: | ---: |
| All primary exceptions | 679 | 679 | 531 | 531 |
| All amounts agree | 641 | 641 | 515 | 515 |
| Also issuer on all roles | 326 | 354 | 254 | 281 |
| Also field tests | 224 | 241 | 158 | 174 |
| Also sole unmarked | 100 | 106 | 70 | 76 |

Reconcile all 367 weak-identity cases, first the [original 341](cn-primary-identity-results-20261228.md)
and then the 26 newly legible cases. Reuse the development
matrix for the issuer, cutoff, and original normal status.
The 287 open cases now span 43 issuers and 100 cutoffs. Among
the 234 normal quoted cases these counts are 36 and 95.
This measures issuer evidence within the **641**. The
separate 73 of 810 without complete numerical agreement
remain unchanged, as do the 240 provider gaps in the
[full grid](cn-development-evidence-results-20261228.md).

## Where the extra links came from

| Issuer | Dates | Normal quoted | Clear fields | Also sole unmarked |
| --- | ---: | ---: | ---: | ---: |
| 000800.SZ | 4 | 4 | 4 | 0 |
| 002052.SZ | 4 | 3 | 4 | 0 |
| 002132.SZ | 1 | 1 | 1 | 0 |
| 002347.SZ | 2 | 2 | 2 | 0 |
| 600020.SH | 6 | 6 | 6 | 6 |
| 600425.SH | 11 | 11 | 0 | 0 |

1. Rebuild 225 covers and their 99 exceptions. Repeat all
   160 earlier readings out of 226 candidate paths. Of the
   66 without a prior decision, 18 were already in a different
   archive on the collection computer. Recheck these for both
   negative and positive evidence. Only seven earlier forms
   could support one of the 19 otherwise unmatched subjects
   without a conflict. Three such subjects could independently
   complete 14 issuer-months. All 14 are among the new 28.
2. Of twelve further subjects in the 26 newly legible cases,
   ten lack a reliable name or period. Check 600425 and 002132
   against six earlier forms. The existing preceding archive
   covers the relevant 600425 dates. These cases supply twelve
   more months. The 600425 identity does not resolve the
   independent reporting precision warning.
3. The first 002347 subject lacks the January-September 2010
   directory. One new annual and half-year page, combined with
   the dated October archive through October 25, contributes
   four reliable earlier reports and two additional months.
   Two other directory gaps coincide with marked reports in all
   seven affected cases. Keep both gaps.
4. In total, check 76 dated paths across the two original
   hosts, with two prior server files and 21 quantitative files.
   On the quantitative computer only, retain ten free originals
   totalling 11,479,668 bytes. Of 31 covers read there with
   PDFium and pypdf, 25 meet the printed form test. Recheck
   shared server evidence by exact metadata and digest. No
   duplicate collection. Preserve different code, legal
   name, incomplete interval and competing version vetoes.

| Remaining reason combination | All | Normal quoted |
| --- | ---: | ---: |
| Name only missing | 88 | 69 |
| No acceptable earlier publication | 74 | 61 |
| Marked title | 51 | 46 |
| Competing period | 34 | 22 |
| Different code detected | 15 | 12 |
| Missing name and period label | 10 | 10 |
| Incomplete interval and marked title | 7 | 7 |
| No anchor and another code | 6 | 6 |
| Competing period and missing name | 2 | 1 |

Counts partition the cases. Alleged names and competing codes
can arise from other references in opening pages. The next
[limited introduction check](cn-primary-introductions-plan-20261228.md)
does not change any current result.

## Reproduction

Use the [inventory](cn-primary-anchor-inventory-plan-20261228.md),
[request boundaries](cn-primary-anchor-sources-plan-20261228.md)
and [final 002347 register](cn-primary-anchor-quota-20261228.md).
On the quantitative computer use the [cover report](../../scripts/report_cn_anchor_covers.py).
Pass only version receipts and hashed cover readings to the
[development reconciliation](../../scripts/report_cn_anchor_effects.py).
Run the second command there. Both run offline in Conda deepstock.

```bash
python -B -m scripts.report_cn_anchor_covers --save
python -B -m scripts.report_cn_anchor_effects --save
```

| Receipt | SHA-256 |
| --- | --- |
| Collection host | `6b0052351fb02e5465ca563de539d9f04ac48b23d5266f775ab028564e0fe1f2` |
| Joint case evidence | `6f3c43b827f00ec824c1a769d73e99fc4a90d0eeed2e0e0e7619bae3e43f44b8` |
