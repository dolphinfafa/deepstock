# Printed 002564 share classes in the 2014 and 2015 controls

December 28, 2026 in China. Follow the [balance plan](cn-control-issuer-balances-plan-20261228.md)
and the [original source register](cn-control-disclosures-results-20261228.md).
All page numbers start at physical page one.

| Balance date or event | CNINFO file | Page | Publication | Explicit page unit |
| --- | ---: | ---: | --- | --- |
| FY 2012 | 62232823 | 34 | 2013-03-20 | no |
| H1 2013 | 62972804 | 23 | 2013-08-22 | no |
| FY 2013 | 63868852 | 36 | 2014-04-19 | yes |
| Distribution | 64026443 | 2 | 2014-05-15 | no |
| H1 2014 | 1200141451 | 30 | 2014-08-20 | yes |
| FY 2014 | 1200883399 | 36 | 2015-04-22 | yes |
| H1 2015 | 1201493941 | 30 | 2015-08-26 | yes |

Both readers agreed on the amounts. 79 of 86 physical rows
were identical across all fields. The header layouts differ.
All 14 endpoints passed total and displayed percentage tests.
There were 35 matching changes and one missing subtotal.
All five links from a preceding December closing to an
available opening agree across issued, restricted and
unrestricted shares. Preserve three missing unit indicators.

## First comparison

Test only quantities found exactly in the frozen Tushare
series. Seven endpoints have all three classes represented
in that series. Each class can occur on a different day.
No missing circulation amount was imputed. In particular,
the 2013 closing unrestricted quantity never occurs there.

| Positive dates | Dates | Tushare rate matches | BaoStock rate matches |
| --- | ---: | ---: | ---: |
| Both years | 402 | 218 | 241 |
| Different rates | 153 | 42 | 65 |

The 87 remaining exchange dates retain their original
status. The 65 disputed BaoStock agreements include
the December 2014 closing printed on April 22, 2015.
Later statements repeat that balance. Do not count
an additional document as a new date. The
[complete comparison](cn-control-fixed-balances-results-20261228.md)
also tests printed balances missing from the daily series.

## Receipts

Run each module with `--save` in Conda deepstock on its
original host. The first verifies the quantitative archive.
The second uses the comparison receipt on the server.
No raw document, market value or changed input in Git.

- `scripts/cn_control_issuer_balances.py`
  `e994e3412a2aa753084b3c5c44f01f0b8c3bf0fbf74fd13fc3876488e7d4a16d`
- `scripts/report_cn_control_issuer_balances.py`
  `acff3b0f503da713a16265d47730fce13d33acd786cb6f9038ccfa09a37558f7`
