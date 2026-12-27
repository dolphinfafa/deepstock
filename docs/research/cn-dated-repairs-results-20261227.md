# A dated evidence register for exceptional C1 earnings

December 27, 2026. The [replay](cn-dated-repairs-plan-20261227.md)
reconciles **253,720 issuer-months across 2,926 issuers**. Signed
trailing earnings are mechanically available for 247,445 observations
in the original history and 253,480 with the supplementary history.
The net gain of 6,035 includes 6,072 newly computable months and
37 that cease to be computable. Neither figure certifies usability.
Both [admissions](cn-monthly-coverage-20261225.md) remain blocked.

## Which history changes

| Fiscal history | Months | Original complete | Combined complete | Different comparative | Ambiguous comparative |
| --- | ---: | ---: | ---: | ---: | ---: |
| Same latest period, complete in both | 245,309 | 245,309 | 245,309 | 18,277 | 141 |
| Advanced period, complete in both | 2,099 | 2,099 | 2,099 | 139 | 2 |
| Additional complete, same period | 5,721 | 0 | 5,721 | 501 | 0 |
| Additional complete, advanced period | 351 | 0 | 351 | 8 | 0 |
| Still incomplete | 132 | 0 | 0 | 0 | 0 |
| Advanced period with a new gap | 37 | 37 | 0 | 0 | 0 |
| No period in the source | 71 | 0 | 0 | 0 | 0 |
| Total | 253,720 | 247,445 | 253,480 | 18,925 | 143 |

Each month uses only releases dated **strictly before** its cutoff.
The [stream reader](../../scripts/cn_release_stream.py) groups
equal-day records before resolving a version. A more recent fiscal
period takes precedence even with missing components. The annual
term uses the full fiscal year. Interim trailing income adds the
current cumulative amount to the previous annual and subtracts the
previous corresponding cumulative amount. All components retain
their own dates. Type 4 comparisons can trigger warnings only.
Neither a later correction nor a changed comparison is carried back.

The [reconciliation](../../scripts/report_cn_release_stream.py)
checked every dated role against the original SQL timeline across
all 108 cutoffs from December 2011 through November 2020. The 132,943
distinct amount tokens are resolved from the archived source decimals
in integer fen. There are 77,486 distinct issuer states. Retain
26,829 cases pointing to 7,818 states, including the warnings on
already complete histories. The [negative control](cn-terminal-control-results-20261227.md)
tests the cost of ignoring those dates separately.

## What can be traced to the page

The [exception register](../../scripts/report_cn_dated_repairs.py)
retains 8,411 distinct keys and 2,750 sets of evidence. These are
the original 6,204 incomplete months, 71 with no source period,
2,099 with a later complete fiscal period and 37 new gaps. They
exclude the 245,309 already complete same-period months.

| Evidence class | Months | Reading |
| --- | ---: | --- |
| [Primary](cn-contemporary-identity-results-20261227.md) with two readers | 2,930 | Reconciled signed amounts with references to the pages |
| [Primary with manual review](cn-component-native-results-20261227.md) | 31 | 39 component uses needed separate readings |
| [Prior terms](cn-residual-terms-results-20261227.md) | 26 | Nine without a recorded caution and 17 with one or more |
| [Former listings](cn-historical-disclosures-20261226.md) | 71 | 67 originals and four using a later comparison on its own date |
| Total with a documentary sum | 3,058 | 9,170 term uses from 1,904 documents for 260 issuers |

All 108 cutoffs have such references, ranging from 12 to 44 months
per cutoff. Of 2,961 primary cases, 2,727 have stronger column
evidence including all 31 manual cases. Keep the 54 annual-only,
357 other-evidence and 322 release warnings separate. Together
these and the 2,961 primary cases reconcile all 3,694 starting
proposals. The other same-period additions comprise 826 same-amount
cases, 420 comparative cases and 781 other cases. The
[2,487 period advances](cn-advanced-periods-plan-20261227.md)
are a separate, overlapping investigation.

The 143 missing 2019 annuals stay unavailable. Among 106 persistent
gaps, 17 appeared on the cutoff and 89 later. Among 37 new gaps,
ten appeared on the cutoff and 27 later. None supplies an earlier
observation. Public evidence supports a dated numerical reading. It
does not prove common accounting scope, actual historical receipt,
execution eligibility or an approved input.

## Reproduction

Run offline on the development server inside the deepstock Conda
environment. The first two commands write only content-addressed
research evidence. A query returns verified dates, warnings, source
classes and available public citations without financial amounts.

```sh
python -B -m scripts.report_cn_release_stream --save
python -B -m scripts.report_cn_dated_repairs --save
python -B -m scripts.report_cn_dated_repairs --symbol 000022.SZ --cutoff 20180531
python -B -m scripts.report_cn_dated_repairs --symbol 000525.SZ --cutoff 20200630
```

The historical symbol in the first lookup resolves to the same
observation as 001872.SZ and retains its comparative warning. The
second preserves the unavailable equal-day report. Eight positive
lookups also checked both former-listing paths, later publication,
dual extraction and manual readings.

- Stream register `029496ede2aacda457711ae1cbc18591a2d459b3a56c9dc2f72d9520be5d37db`
- Exception register `9d708222fb11c41b568ac72975aa1d6ff62c8991a44c175211ceef96fc0e2667`

No sealed months, portfolio construction, price or return inputs,
trading, live changes or data purchase.
