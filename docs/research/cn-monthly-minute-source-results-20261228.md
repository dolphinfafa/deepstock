# Retrospective minute coverage on the fixed monthly identifiers

December 28, 2026 in China. [Study design](cn-monthly-minute-source-plan-20261228.md)
and [budget](cn-monthly-minute-volume-plan-20261228.md).
The quantitative computer verified all 203 files available
for the 204 historical codes. This supplies activity labels
for 306 of the 307 development dates previously without
usable five-minute grids. None are cleared for execution.

## Origin and reproducibility

The [public revision](https://huggingface.co/datasets/neigezhu/china-a-share-1min-ohlcv/tree/ba589a11534825044fe5a6b84838f50ba8d8d188)
and [dataset card](https://huggingface.co/datasets/neigezhu/china-a-share-1min-ohlcv/blob/ba589a11534825044fe5a6b84838f50ba8d8d188/README.md)
declare an Apache 2.0 release, shares and zone-naive times
in Asia/Singapore (UTC+8 for this period). The source
combines historical series. Common upstream data remain
possible. No vintage or historical delivery is certified.

- Verified both repository indexes, nine metadata objects
  and the size, SHA-256 and observation receipt for every
  file. Total security file bytes were 2,020,882,842.
  An initial request stopped locally at a repository redirect
  before contacting storage. A metadata check confirmed the
  linked hash and destination. No rejected request, login,
  account change, external inference or purchase was needed.
- The original Parquet partitions contain complete symbols.
  The reader filtered the fixed 2010-2020 dates and projected
  only identity, timestamp and volume. No prices or sealed
  records were selected. The files stay private on Windows.
  The server received only derived hashes, counts and
  activity timing in nine blocks with a sealed index.
- The isolated PyArrow 27.0.0 CPython 3.12 Windows AMD64
  wheel SHA-256 was
  `8710545f7422c83fffd6e94483ecbdfb9e88d8dbf66c09aa6ba69c8d5c152f24`.
  It is outside the project's import path by default.
  Under Conda deepstock on that host, set the process
  search path for this replay only.

```powershell
$env:PYTHONPATH = "$PWD\artifacts\takeover-20261224\minute-reader85\modules;$PWD\src;$PWD"
1..4 | ForEach-Object { python -B -m scripts.cn_monthly_minute_source --stage $_ --save }
```

## Observations

| Cumulative file count | Selected dates | Complete | Partial | Missing symbol | Minute rows |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 11 | 11 | 0 | 0 | 2,651 |
| 2 | 42 | 40 | 2 | 0 | 10,120 |
| 5 | 74 | 71 | 3 | 0 | 17,831 |
| 203 | 1,852 | 1,776 | 70 | 6 | 444,816 |

All 1,846 observed dates include positive volume. None have
duplicates, out-of-order or unexpected labels. A complete
day has 241 labels including 09:30. All six missing dates
are under 000043.SZ. No alias was used. Verification proofs
in replay order follow.

- `a3b8ca6a23875f4a1fa162f498324463861c3b607cca5d35d258e39becd11b98`
- `9f154319c44d39c0ce94dccdf7ade647841a9ab465953eaf07bfb748a2491c74`
- `23a021912fbe665544a175e72719a23e1395c4b7433e8577db86f10a5fd6c628`
- `97608de3d1b058ffb3541a4c29c5ba26fa6567ae847b7b1179eb7765849e7f9a`
- Transfer index `c34500c98e714a978b6c6b6cffacd85a25fa695f71d31950a7b83ef201937b74`.

The [server comparison](cn-monthly-minute-volume-results-20261228.md)
keeps partial and mismatched quantities distinct. The source
supports historical checks only.
