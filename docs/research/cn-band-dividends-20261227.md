# Distributions behind 70 Shenzhen reference differences

December 27, 2026. The [70 issuer documents](cn-band-cash-20261227.csv)
identify the gross cash that reproduces the quoted daily previous
close in all 70 cases. Each lower endpoint matches the previous
raw close times 90%, whereas its upper endpoint uses the reference
after subtracting cash. Preserve both columns. Do not turn this
diagnostic into a corrected price, a trade or an approval.

## Archive and terms

The [fixed verification](cn-band-verification-plan-20261227.md)
covers 68 issuers on 18 sessions. There are 58 cases in 2011,
nine in 2013 and three in 2014. On the evidence host 243 earlier
directory receipts supply 64 original issuer keys. Four dated
searches supply the other four. Require the historical code,
printed name and subject on the corresponding dates. The issuer
name can occupy its own field outside the announcement title.
The 70 issuer windows of 30 prior calendar days through each
observation returned 312 dated entries on 70 pages.

The action words matched 71 titles. For 002312.SZ, distinguish
the [March 27 application](https://static.cninfo.com.cn/finalpage/2014-03-27/63733168.PDF)
from the [April 19 implementation](https://static.cninfo.com.cn/finalpage/2014-04-19/63868278.PDF).
Of 20 additional titles bearing warning or change words, the
two generic [correction](https://static.cninfo.com.cn/finalpage/2013-08-01/62890854.PDF)
and [supplement](https://static.cninfo.com.cn/finalpage/2013-08-17/62953747.PDF)
for 000523.SZ concern an asset acquisition. The remaining titles
describe other matters. Keep their metadata and the three associated
documents separate from the 70 distribution notices.

The quantitative computer verified 73 originals, 9,481,671 bytes
and 164 pages. The isolated PDFium and pypdf readers agree on
all extracted terms and page references. Require the original
code, an explicit pre-tax amount per ten shares, record date,
ex date and expected payment text. No actual payment is verified.
No numerical bonus or capitalization ratio was detected in the
70 texts. An application, generic heading or change in adjustment
factor cannot identify an issuance. No new shares or trading dates
are assumed from those phrases.

- All 70 notices are dated before the record day. The lead to
  the observed session was six days for 23, seven for 39, nine
  for four, ten for three and thirteen for one. Each record day
  is the immediately preceding exchange session. Use the A-share
  dates in [000869.SZ](https://static.cninfo.com.cn/finalpage/2011-06-07/59514882.PDF#page=2),
  [000028.SZ](https://static.cninfo.com.cn/finalpage/2011-06-09/59528768.PDF#page=2)
  and [000541.SZ](https://static.cninfo.com.cn/finalpage/2011-06-16/59558458.PDF#page=2).
  The B-share record dates are later.
- [002015.SZ, page 1](https://static.cninfo.com.cn/finalpage/2011-06-09/59528787.PDF#page=1)
  gives CNY 0.20 per ten on the original capital. After an earlier
  rights offering, the notice changes the share count from
  201,088,000 to 239,942,410. The actual gross term in that
  notice is 0.167613. Preserve the two figures and the tax basis.
- Two rendered dates contain a page break with the folio inside
  the extracted text. [000861.SZ, pages 1 and 2](https://static.cninfo.com.cn/finalpage/2011-06-24/59590276.PDF#page=1)
  carries the year at the foot of the first page and the remaining
  date on the second. It reads July 1, 2011. The
  [June 23 account](https://msn.finance.sina.com.cn/20110623/1712136300.html)
  and [later interim report](https://static.cninfo.com.cn/finalpage/2011-08-09/59789586.PDF#page=16)
  agree. A similar split precedes the September 30 payment date of
  [000637.SZ](https://static.cninfo.com.cn/finalpage/2011-09-24/59992968.PDF#page=2).
  Two other payment references, 000748.SZ and 002124.SZ, span
  pages without an inserted folio. Retain the two-page locations.

### Contradictory years on the printed page

Sixty-eight have both dates matching the observation. The
other two have different conflicts. Both readers and the rendered
originals preserve the printed year in each instance.

- [000619.SZ, page 1](https://static.cninfo.com.cn/finalpage/2011-06-16/59558629.PDF#page=1)
  gives June 22, 2011 for the record, June 23, **2010** for the
  ex date and June 23, 2011 for payment. The
  [contemporary newspaper](https://epaper.stcn.com/paper/zqsb/page/1/2011-06-16/D010/72751308155459362.pdf#page=1)
  repeats the wrong-year sequence. A [dated summary](https://finance.sina.com.cn/stock/s/20110616/07189999367.shtml)
  gives June 22 and June 23. A matching amount and expected
  payment cannot repair the printed ex date.
- [002490.SZ, page 1](https://static.cninfo.com.cn/finalpage/2011-06-04/59515347.PDF#page=1)
  gives June 10 and June 13, 2011 for A-share record and ex
  dates. The A-share cash transfer clause says June 13, **2010**.
  Keep H-share arrangements separate. Preserve this conflict
  even though the price calculation uses the ex date.

## Arithmetic

For an ordinary cash-only distribution, compare with the
[historical Shenzhen rule](https://www.szse.cn/disclosure/notice/general/t20060515_499577.html),
[2011 explanation](https://investor.szse.cn/video/t20110218_538014.html)
and [2012 revision](https://docs.static.szse.cn/www/disclosure/notice/general/W020180328432730577292.pdf#page=17).
A value of one yuan per ten represents ten fen per share. Use
decimal subtraction on the original raw close. Round that result
half-up once to a fen. This is a formula diagnostic with no assertion
about exceptional instructions for a particular issuer.

| Comparison with the daily reference | Matches of 70 |
| --- | ---: |
| Direct subtraction with no rounding | 65 |
| Round gross payment first and subtract | 68 |
| Subtract gross payment and round the result | 70 |

The two ties have different outcomes under the last two methods.
[000930.SZ](https://static.cninfo.com.cn/finalpage/2011-06-09/59528834.PDF)
announced CNY 0.35 and [000601.SZ](https://static.cninfo.com.cn/finalpage/2013-08-13/62932131.PDF)
0.25 per ten. These give 3.5 and 2.5 fen per share. The other
three fractional cases are 002015.SZ, 002189.SZ and 000637.SZ.
The [complete session review](cn-band-paired-results-20261227.md)
separates 69 incidental numerical matches from the 70 distinct
ones. It also reports the three different Shanghai monthly cases.

## Offline reproduction

Run in the local deepstock Conda environment on each host. Keep
the original archive intact. Transfer only the verified public
document index to the quantitative host. Reuse the existing
isolated readers. The public terms table carries no trading prices.

| Host and module | Verified output SHA-256 |
| --- | --- |
| Linux `scripts.cn_band_announcements --export` subject list | `a78d607e298e692a997a0e9ee5a403a555e35c1eca813ec4f3e5d5a5f0a50539` |
| Windows `scripts.capture_cn_band_announcements` | `26cf58c6a72dfc9e13f7ed98fea9fdb664c0312b2857a6ef2d5c2cf4dc40882f` |
| Windows `scripts.report_cn_band_cash --refresh` page readings | `58ac7958622fd826005a6c38396e8e5ea6affa62c10ed5163d432aa44b41c12c` |
| Same command, printed terms | `1220161dde37f5b09c8380f65db23ba870980b473303b93214a7cba084c14f12` |
| Public terms table, excluding header | `197def54919eb22dd53e6107f6f8edd9c25aad822a2dbcc32d526a9bca467dff` |
| Linux `scripts.report_cn_band_dividends --save` | `97a659d98098c5f27c436f93386a0b05cfcd6bf3858aee7c769995517789b9f7` |
