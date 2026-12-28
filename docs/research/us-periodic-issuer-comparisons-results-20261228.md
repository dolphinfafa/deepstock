# How many companies have both reporting sections in both years?

December 28, 2026 in China. In the selected **2024
filing cohort**, 62 distinct issuers have at least one
matched comparison with long linked management
discussion and risk factors in both filings, including
only two with such coverage at **both frequencies**.
This describes document coverage. No result about
company risk or price movements follows from it.

## Each issuer counts once per row

The [comparison plan](us-periodic-issuer-comparisons-plan-20261228.md)
joins [173 annual](us-periodic-complete-years-results-20261228.md)
and [514 quarterly](us-periodic-complete-quarters-results-20261228.md)
current filings. Preserve all 687 entries at 174 issuers.
Exactly 1,348 of the 1,370 required original documents
have receipts. No duplicate original across entries.
The repeated issuers and the two navigation checks are
dependent observations.

| Requirement in both originals | Annual | Quarterly | Intersection | Union | Union, unique member |
| --- | ---: | ---: | ---: | ---: | ---: |
| Both documents | 171 | 168 | 167 | 172 | 170 |
| Matched fiscal period and single registrant | 154 | 155 | 150 | 159 | 157 |
| Also management discussion | 71 | 55 | 42 | 84 | 83 |
| Also risk factors, first reading | 82 | 9 | 4 | 87 | 86 |
| Also risk factors, reviewed | 82 | 15 | 6 | 91 | 90 |
| Both sections, first reading | 58 | 5 | 2 | 61 | 61 |
| Both sections, reviewed | 58 | 6 | 2 | 62 | 62 |

The two common registrants are CIK 789019 and
1069183. The 58 annual pairs and 13 quarterly pairs
span 56 annual-only, four quarterly-only and two
common issuers. Requiring a unique first month
membership keeps every jointly covered issuer. The
review added just one company to the union.

## What had already changed by acceptance of the next original?

Each link requires the same CIK, fiscal end, form,
document, accession and strict order of SEC acceptance
times. The table records the explicit scope in each
SEC note. No amendment has been substituted.

| Earlier report | Scope identified in the public note | Both sections qualify in original pair |
| --- | --- | --- |
| [ADM June 2023](https://www.sec.gov/Archives/edgar/data/7084/000000708423000033/adm-20230630.htm) | Item 5 tagging | No |
| [Wells Fargo June 2023](https://www.sec.gov/Archives/edgar/data/72971/000007297123000142/wfc-20230630.htm) | Cover share count | No |
| [Elevance June 2023](https://www.sec.gov/Archives/edgar/data/1156039/000115603923000102/elv-20230630.htm) | Item 5 tagging | No |
| [Ceridian March 2023](https://www.sec.gov/Archives/edgar/data/1725057/000095017023062419/cday-20230331.htm) and [June 2023](https://www.sec.gov/Archives/edgar/data/1725057/000095017023062425/cday-20230630.htm) | Item 4 controls | Neither |
| [Walgreens Boots Alliance August 2023](https://www.sec.gov/Archives/edgar/data/1618921/000161892123000106/wba-20230831.htm) | Item 15 investee statements | No |
| [Ceridian December 2022](https://www.sec.gov/Archives/edgar/data/1725057/000095017023062413/cday-20221231.htm) | Items 8 and 9A on controls | Yes |

Keep the one qualifying annual pair flagged. A scope
label cannot prove literal identity. Another twelve
changes follow the original under review and stay
outside its information set. No similarity, inference,
return, model, trade, optimization or sealed access.

## Reproduce

Use Windows Conda deepstock and the offline [issuer
reader](../../scripts/report_sec_periodic_issuer_comparisons.py)
with `python -B -m scripts.report_sec_periodic_issuer_comparisons --save`.
The record SHA-256 is `89aee650a0c222ab3732abce3cfeac3dbdee8f622e2796292aaead81856c5df0`.
