# Cross-source activity for fixed Shenzhen controls

December 28, 2026 in China. [Alternate pilot](cn-monthly-minute-alternate-plan-20261228.md)
has 240 labels for each of six original dates. Literal
quantities disagree on all six, while the three ordinary
sessions first trade at 09:31 and the other three first
trade at 10:31. Use a time-only cross-check. The pinned
[public file list](https://huggingface.co/datasets/adrianteller8838/StockChina-Minute/tree/dc0aab6652a63cd1a6e3997b988663175b476428)
has 1,450 Shenzhen symbols, including 105 of the original
204 names and no Shanghai file. It differs materially
from the broader catalog description.

## Selection fixed before further files

Reopen the 307 primary observations. Take every Shenzhen
name with at least one of the following conditions.

- Month end or the first subsequent session.
- Missing or failing either original grid or daily total test.
- Any literal activity inside a calendar interruption,
  including on a day with a different total.

This selects 45 symbols including the pilot, 62 monthly
dates, 48 of their ordinary controls and 117 other frozen
dates. Keep the original development dates only.
Symbol-list SHA-256
`7c0771253a371fee4134d71f22ae8c7591302fe70086628a2fc349c396fd39d5`.
Ordered file and date SHA-256
`424f12a2273b4d247a6b792015b7d1aa15ee9ed45573dd08ff86d2c7b636f2c5`.

- Preserve the public repository and reader restrictions
  of the pilot. Maximum cumulative size 3,923,733,943 bytes,
  including 90,862,548 held. Maximum individual size
  104,535,899 bytes. Retain free space of at least 12 GiB
  plus the remaining size. No more than one request per
  security, serial with at least two seconds between names.
  Require direct route and response, source checksums and
  receipt timestamps. Stop on refusal or schema failure.
- First check 000751.SZ, 000820.SZ, 000409.SZ and 002691.SZ
  in that order. They cover a daily conflict, the primary
  interruption, an original pilot and a name with two daily
  differences. Check source quality before taking the
  remaining forty in sorted order. No code substitutions.
  Retain every original, report missing or fractional
  amounts separately and do not infer units or scale.

## Activity comparisons

1. Retain both literal clocks. Compare the presence of a
   positive bar on each of 240 common labels. Also test
   the prespecified union of 09:30 and 09:31 in source
   one against 09:31 in source two. Keep both comparisons.
   Report first and last positive time, the count before
   10:30 and the first time relative to 10:30. Do not
   shift other labels. No adjustment-factor reading.
2. Cross-check calendar endpoints separately on each file,
   with the earlier two minute conventions. Check the
   original 000043.SZ dates separately. Do not merge
   sources, infer a fill, repair missing amounts, count a
   halt flag as absence of trading, or change either
   admission decision. Keep all contradictory observations.
3. Use the Windows collection host and server under Conda
   deepstock. Only time, counts and hashes in the server
   evidence. No return, holdout, new service or trading.
