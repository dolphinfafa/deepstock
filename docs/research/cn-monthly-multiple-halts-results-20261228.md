# Recovering complete printed intervals on the original C1 controls

December 28, 2026 in China. **47 of 101 ambiguous strings**
contain multiple complete periods. They can be parsed
without dropping a component. The [frozen adapter](../../src/deepstock/research/portfolio/adapters/cn.py)
still withholds every original opening. The archive also
has 2,011 blank single suspensions. No missing end, quote
or price was supplied.

## Replay of the archive

The [design](cn-monthly-multiple-halts-plan-20261228.md)
replayed 2,112 disputes and 878 known delays for 1,556
issuers. All 2,990 reproduced the original outcome of the
opening check. Three sessions for 000043.SZ (January 31,
March 15 and October 23, 2012) use 001914.SZ in the archive.
The existing historical mapping preserves the exchange code,
the recorded code and the issuer. No extra identity was added.

| Original suspension field | Days | Printed 09:30 start | Multiple in monthly calendar |
| --- | ---: | ---: | ---: |
| Blank S without R | 2,011 | Unknown | 0 |
| Blank S plus R | 52 | Unknown | 0 |
| Open-ended S | 2 | Unknown as a complete period | 0 |
| Complete single delay | 878 | 878 | 0 |
| Multiple periods | 47 | 32 | 8 |

Four of the 47 also carry a separate resumption marker.
The 47 have 95 distinct printed intervals. One record
has three. Twenty-eight have touching endpoints. Two
are printed in reverse time order, including a one-digit
hour. Keep the original text, order and resolution even
when checking coverage in chronological order. The two
open ends are 000078.SZ on March 20, 2015 and 000979.SZ
on August 28, 2018. Neither is a monthly observation.

Of eight multiple records in the monthly calendar,
one is at cutoff, none on the first session and seven
later. Two start in the opening minute and six later.
All 878 control periods start in the opening minute.
Of the controls, 53 are at cutoff, 34 on the first
session, 154 later and 637 outside the monthly windows.
The [Tushare field description](https://tushare.pro/document/2?doc_id=214)
documents the suspension field and S/R markers. It gives
no second-level guarantee for the observed minute strings.
See the [separate evidence](cn-monthly-halt-validation-results-20261228.md)
before interpreting any recovered time.

## Replay

In server Conda deepstock run the [isolated parser](../../scripts/report_cn_monthly_multiple_halts.py)
on the checksum-verified development archive.

```bash
python -B -m scripts.report_cn_monthly_multiple_halts --save
```

SHA-256 `fc2e5fa88cbaec80fefbbdc2ff07efe120c50acf1201d77bc5d3f10ef2860502`.
