# Listing dates and first-day quote limits

December 26, 2026. The [calendar audit](cn-monthly-coverage-20261225.md)
found 337 first-session quotes outside the supplied price band and
58 at other times. [The fixed activity list](cn-intraday-activity-plan-20261226.md)
preserves all 395. The 337 first-session exceptions are on 170 dates,
from January 6, 2010 through December 25, 2017. They include two
month-ends and 14 second through fifth sessions. None had a full year
of listing history. The ordered first-session exception set has hash
`90d81766fe1ba3daeb6ffa0cce8f1645d7cb177ca37ca0e7b34445b8a3ad5f94`.
An initial master date by itself does not establish an IPO.

## Fixed source checks

1. Use all first listing dates in the development master as controls.
   Use existing [new issue access](https://tushare.pro/document/2?doc_id=123)
   on its original host. Only request symbol, subscription day, listing
   day and issue price. Request by subscription year from January 2010
   to November 2020, keeping the last month of development out of
   subscription queries to avoid new listings in the sealed period.
   Preserve missing dates at the outer boundaries. No paid access, no
   retries after a refusal, no replacement dates or credentials.
2. Compare only the original historical code and exact listing date.
   Recompute every first-day band exception independently with decimal
   prices. Test whether the published upper **and** lower limits
   reproduce the ordinary 10% formula or the 44% up and 36% down
   envelope using the issue price and separately the supplied reference.
   Require exact agreement in fen and conventional half-up rounding.
   Also record the 20% call-auction range separately. Count disagreement,
   no reference, no exact listing and ambiguous matches. No estimate
   from a stock's actual change or later close. No implicit exemption.
3. Review earlier issuer evidence of listing date, IPO versus exchange
   of shares or relisting, issue price and issuer identity for the
   exceptional group. Retain the original receipt, publication day,
   actual listing day and the two datasets' identity and date differences.
   Use ordinary IPO documents in their own right and retain unresolved
   and exceptional listing types separately. Do not use a conversion
   ratio or reference price as an IPO price.
4. The result is a private historical check. It makes no adjustment to
   any price, auction eligibility, risk flag, signal, strategy,
   holdout, entry or performance metric.

## Why ordinary bands and allowable orders differ

The historical [Shanghai rules, page 10](https://www.sse.com.cn/lawandrules/sselawsrules/repeal/rules/c/10635595/files/7fa9138e76f14163b708c8c2df15a0cf.pdf#page=10)
separated an exemption from daily price limits and the restrictions
on orders in an opening call. [Shenzhen guidance](https://investor.szse.cn/video/t20110720_537881.html)
explains the original first-session distinction. Its
[December 2013 update](https://www.szse.cn/aboutus/trends/news/t20131216_518435.html)
describes a narrower call auction and the possibility of no match.
[Shanghai's corresponding explanation](https://www.sse.com.cn/aboutus/mediacenter/hotandd/c/c_20150912_3988713.shtml)
distinguishes an 80% to 120% call from a 64% to 144% range in continuous
trading. [Shenzhen's June 2014 notice](https://www.szse.cn/www/disclosure/notice/company/t20140613_508770.html)
and [questions and answers](https://www.szse.cn/aboutus/trends/news/t20140613_518480.html)
describe the full-day order bounds separately from the auction.

These comparisons test the supplied fields against specified formulas.
No formula match certifies that a particular rule applied to a security.
A daily open can be the first continuous trade when a call did not
produce a match. The [C1 admission requirements](cn-monthly-c1-preregistration-20261224.md)
still require explicit evidence of the limit state and opening status.
