# Seven missing warm-up observations have earlier issuer statements

December 28, 2026 in China. Following the [document
plan](cn-monthly-warmup-issuers-plan-20261228.md), the
quantitative computer retained all four cited issuer
PDFs. There are 586,328 original bytes across 46 physical
pages. Both readers agree on the exact normalized text
of each selected page and confirm the correct first-page
security code and full date of the earlier suspension.

| Issuer | Event date | Later dated statement | Reviewed pages | January 2010 dates covered |
| --- | --- | --- | --- | --- |
| 000156 | April 13, 2006 | [April 30, 2008](https://disc.static.szse.cn/disc/disk01/finalpage/2008-04-30/4cb138ed-7a70-4268-8161-0d9a96f10e33.PDF) | 1 and 2 | 4, 5, 6 |
| 000403 | April 27, 2007 | [May 4, 2009](https://static.cninfo.com.cn/finalpage/2009-05-04/52034098.PDF) | 1 | 4, 5 |
| 000732 | May 11, 2007 | [April 25, 2008](https://static.cninfo.com.cn/finalpage/2008-04-25/39118780.PDF) | 1 | 4, 5 |
| 000732 | May 11, 2007 | [October 14, 2008](https://static.cninfo.com.cn/finalpage/2008-10-14/44159334.PDF#page=3) | 3 | Same two observations |

The first document needs the two pages together.
Both copies of the 000732 history support the same
year despite the conflicting original date fields in the
[fixed review](cn-listing-dates-results-20261227.md).
They explain January 2010. They cannot supply an earlier
receipt in May 2007. The 2006 HTML request that previously
failed was never repeated. No directory or alternate
issuer lookup was used.

The four attempts have separate timestamps and retained
hashes. These are modern receipts. The current versions
do not prove exact first dissemination to a historical
investor. Only the checked issuer, date, source and review
metadata were supplied to the server. The [listing
stream](cn-monthly-listing-events-results-20261228.md)
retains both availability calculations.

On Windows in Conda deepstock the [offline reader](../../scripts/report_cn_monthly_warmup_issuers.py)
can be reproduced with
`python -B -m scripts.report_cn_monthly_warmup_issuers --cache artifacts/takeover-20261224/filing-readers30/names --save`.
The private metadata has SHA-256
`ab1961c564101e24e1cdd4d060fb204f2ecba95a912bc93e00b06085c77303d7`.
