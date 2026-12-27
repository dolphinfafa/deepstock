# What remains missing after dating every C1 earnings gap

December 27, 2026. The [registered review](cn-missing-chronology-plan-20261227.md)
covers all 240 unresolved issuer-months in the 253,720 development
observations aged at least a year. The provider calculation is
unchanged at 253,480. There are 96 permanent issuers in the review.
Follow-up FY2019 disclosures in the [second check](cn-late-annual-plan-20261227.md)
are outside the original cutoff, in a separate register.

| Reason or evidence | Issuer-months | Treatment |
| --- | ---: | --- |
| Former listing with originals already checked | 67 | Documentary calculation only |
| Former listing with newly corroborated original | 4 | Keep the later comparison at its own date |
| Other signed calculation with no prior warning | 9 | Documentary calculation only |
| Different prior comparison under 000022.SZ | 6 | Keep warning under permanent key 001872.SZ |
| Cancellation under 002052.SZ | 8 | Keep both source and warning |
| Prior comparison only under 601558.SH | 3 | Missing separate earlier original |
| FY2019 filed on cutoff | 27 | Unavailable |
| FY2019 filed after cutoff | 116 | Unavailable |

## The 97 documentary calculations

The five issuers have 49 distinct attributed periods and 287 term
uses. All original 48 cited filings were verified by hash. Seven
earlier directory receipts and three additional responses cover
5,015 issuer-days and 92 directory entries. There are 49 relevant
full reports including the separately located original. Of these,
46 have unmarked titles, two are cancelled and one is revised.
There were 279 uses with one unmarked title and eight with a
cancelled title. Two uses have multiple visible reports. All
references precede their cutoffs. No other full version was left
unexamined within the registered definition. Today's title status
cannot establish when a cancellation was known.

The [October 22, 2010 third quarter report](https://static.cninfo.com.cn/finalpage/2010-10-22/58554677.PDF#page=13)
of 601268.SH has an identifiable cover, summary on page 3 and
consolidated statement on pages 13 and 14. The summary and
statement agree for both the quarter and the cumulative period.
The January to September amount matches the comparative column
in the October 25, 2011 report. Both native readers agree.
Replacing just that term **in a separate check** reproduced the
exact four signed calculations at December 30, 2011, January 31,
February 29 and March 30, 2012. The [earlier register](cn-historical-disclosures-20261226.md)
still cites the later comparative on its actual date. This raises
the number with separate former-listing originals from 67 to 71.

For 601558.SH both the full-year third-quarter directory query and
the narrower October to December interval returned no original for
the earlier period. The three uses remain comparative-only.
The [17 existing cautions](cn-residual-terms-results-20261227.md)
are unchanged. In total, 80 documentary observations have no
remaining warning of these specific kinds. No private panel was
rewritten or admitted.

## The 143 unavailable observations

All 143 lack the intervening FY2019 result under the dated rule,
including 106 earlier gaps and 37 new ones. Current terms are
142 March and one June quarter. Among 91 issuers, 49 miss one
month, 34 miss two, seven miss three and one misses five. The
median lag from the affected cutoff to the first public full
report is 25 calendar days, including same-day cases. The maximum
is 124 days. Summaries and full reports have the same first date.
The public directory and provider agree on that day for 90 issuers.
For 603085.SH the provider shows June 25 and the full report
June 29. Both imply the June 30 cutoff in this calendar.

The earliest subsequent cutoff agrees for all 91. There are three
on May 29, 65 on June 30, 21 on July 31, one on August 31 and one
on October 30. The original monthly observations stay missing.
At the first subsequent cutoff the original cross-check found
77 agreements by amount and date, 62 of them single unmarked
reports. Two readers then revisited all 16 warning or identity
cases in the 112 reports, including versions published later.
The page geometry check covers 66 unique pages across 14 issuers.
Twelve reports present cents, three use thousands of yuan and
one uses whole yuan. No guessed digits, sign repairs or tolerances
were used. For two 600671 reports the other codes belong to named
companies in the definitions. For 002359 an earlier report was
mentioned separately. Original conflict flags remain recorded.

| Check at the first subsequent cutoff | Issuers |
| --- | ---: |
| Consolidated parent earnings agree across visible versions | 91 |
| Amounts and provider publication day agree | 90 |
| Both checks pass without a remaining numeric warning | 85 |
| Also only one unmarked filing | 69 |

Consolidated annual earnings less the four reported quarters in
fen differ by +60,971,396 for 000923, -31 for 000939, +50,815,842
for 000980 and +1 for 600086. For 002355 the summary on page 6
is one fen above the statement on page 77. The quarter sum agrees
with the latter. All five stay flagged. There are no opposite signs
or zeros among the 16 rechecks. For 600634 the August 25 original
and November 25 revision differ. The type 5 and type 1 values
match their respective filings. The November change remains outside
the first subsequent cutoff on August 31. One split amount in
the November statement required its physical column boundaries.

## Independent reproduction

Use the server's deepstock Conda environment and the two original
PDF modules. Use the private archive as the default base. Use
`--cache` for annual readings and checks with the existing
local reader cache. Regenerate the native cache if needed using
the same readers. Invoke each listed module with `python -B -m scripts.MODULE`.
Use `--save` for intermediate registers except the original
document check. No network flag is needed. The first command below
returns no later filing date. The optional second view is retrospective.

```bash
python -B -m scripts.report_cn_missing_chronology --symbol 603085.SH --cutoff 20200430
python -B -m scripts.report_cn_missing_chronology --symbol 603085.SH --cutoff 20200430 --following
```

| Server module | SHA-256 |
| --- | --- |
| capture_cn_missing_original | `6ad60289ff22976389a87b4bbec2cc79a15939f1e1f94f0df4006bd7f76bbda3` |
| cn_missing_directory | `fba9a8c57aca21edf1c87e4859939620f5536bc89d3dd89559ea9dd2d49912eb` |
| report_cn_late_cutoffs | `8a6c732acf7030991e0d0f4056eb8a6079d6f288855f1fdfd5015861ae180ffe` |
| report_cn_late_readings | `38f8944fa182127ab49739f99df32e32159cec05ad019eb28d60f18af7d07c88` |
| report_cn_late_versions | `991f3daedb9d60bd178d03e59126d6dfc906bd559b5a1f7e96ea9a1e73e10d7c` |
| report_cn_late_grids | `5c12e5c7bd10ffc549387e3b5b9741d076862b1d4968bfcaa75af2ab066e4775` |
| report_cn_late_checks | `d971d982eee3565428826926e487d5371224f70745ed40cdd8a0639347179e9f` |
| report_cn_missing_chronology | `533f48d38b6c9df403d1ac5a23230f73e3d69f9f6b12b5a68ec9eef301d09863` |

No rank, return, sealed measurement, new paid service or live
change. The two admission failures remain in force.
