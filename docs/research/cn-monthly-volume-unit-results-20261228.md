# Rounding volumes to lots breaks 488 previous agreements to explain two dates

December 28, 2026 in China. Keep the exact daily shares.
[Nearest hundred](cn-monthly-volume-unit-plan-20261228.md)
would explain two selected dates at the precision of both
Tushare rates. It breaks all eight BaoStock six-decimal
checks for those four earlier cases and their controls.
The two fits were known before this diagnostic.

| Market and date | Issuer | Uses alone | Direction to nearest | Both Tushare rates fit afterwards | Within 50 shares of joint range |
| --- | --- | ---: | --- | --- | --- |
| Shanghai 2014-05-29 | 600109 | 13 | Up | No | No |
| Shanghai 2014-10-27 | 600023 | 11 | Up | Yes | Yes |
| Shenzhen 2014-12-25 | 002241 | 13 | Down | Yes | Yes |
| Shanghai 2019-05-20 | 601828 | 12 | Up | No | No |

On the [original evidence](cn-turnover-earlier-results-20261227.md)
each case has equal quantities across providers. All four
miss the unrestricted Tushare interval, three also miss
the free basis. Both controls and cases fit the second
rate at six decimals before rounding. None is a half-lot
tie. Truncation explains only the downward case and a
ceiling explains only the upward October case.

For 367 original cases and their 367 paired controls, both
reported quantities give the same following counts. Test
unrestricted and free turnover jointly at four decimals.
Zero and tie observations remain in the archive.

| Group | Exact shares | Floor | Nearest | Ceiling | Nearest loses | Nearest gains |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Cases | 83 | 54 | 71 | 54 | 14 | 2 |
| Controls | 367 | 255 | 309 | 263 | 58 | 0 |

## Same exchange and date, unrestricted basis only

| Day | Usable | Exact fits | Nearest fits | Both | Lost | Gained | Neither |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 2014-05-29 | 884 | 883 | 825 | 825 | 58 | 0 | 1 |
| 2014-10-27 | 897 | 896 | 839 | 838 | 58 | 1 | 0 |
| 2014-12-25 | 1,416 | 1,414 | 1,185 | 1,184 | 230 | 1 | 1 |
| 2019-05-20 | 1,455 | 1,454 | 1,312 | 1,312 | 142 | 0 | 1 |
| Total | 4,652 | 4,647 | 4,161 | 4,159 | 488 | 2 | 3 |

Reconciled two identical aliases in each Shenzhen input.
No missing or unusable pairs, no printed zeros. There are
4,424 fractional lots, 60 volume half-lots and 24 rate
boundaries under at least one conversion. Rounding down
fits 3,852 and rounding up fits 3,748. The only gains for
nearest are the two already identified. Applying it to
those dates alone would be selective. This controls only
for the archived venue and date, with no generalization to
other dates or claim of a vendor algorithm.

On the server under Conda deepstock after the [register](cn-monthly-source-register-results-20261228.md),
run `python -B -m scripts.report_cn_monthly_volume_unit --save`.
SHA-256 `f4be747121c63b97380e8fdd40a361bde048f246adbc3c40dc6982d9ba825618`. No input,
admission, order, outcome or sealed data changed.
