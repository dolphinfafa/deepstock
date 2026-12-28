# Historical Shanghai quotation and announcement codes

December 28, 2026 in China. Keep 601360.SH as the
opaque market-data key across development. For the
[separate diagnostic](cn-monthly-shanghai-code-plan-20261228.md)
only, quote 601313.SH through the last earlier quotation
on February 14, 2018 and 601360.SH from February 28.
The frozen adapter, order ties and the two Shenzhen
mappings are unchanged. There is no quotation code
during an observed full suspension.

| Development dates | Days | Quoted | Halt | Resume | Monthly cutoffs | Quoted cutoffs |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Before listing | 494 | 0 | 0 | 0 | 1 | 0 |
| Prior to effective change, listed | 1,486 | 1,368 | 118 | 5 | 73 | 67 |
| From February 28 | 694 | 684 | 10 | 2 | 34 | 34 |

All 2,052 quotes and indicators, 2,180 adjustment
and band rows per feed and 135 halt or resumption
rows use the current master key. No feed has a
second or predecessor key for this issuer.

The [2012 issuer listing, p. 4](https://static.cninfo.com.cn/finalpage/2012-01-13/60439343.PDF#page=4)
states January 16 and the old security code. The
[proposal](https://static.cninfo.com.cn/finalpage/2018-02-02/1204386750.PDF)
precedes the [suspension notice](https://static.cninfo.com.cn/finalpage/2018-02-13/1204419027.PDF)
and [implementation, pp. 1 and 5](https://static.cninfo.com.cn/finalpage/2018-02-23/1204428590.PDF).
The [exchange retrospective table](https://www.sse.com.cn/aboutus/publication/factbook/documents/c/10170563/files/9f33f39ecb1c4546a88ec88b81105434.pdf#page=143)
indicates February 26. February 22, 23, 26 and 27
were all halted. The [issuer quarterly report](https://static.cninfo.com.cn/finalpage/2018-04-27/1204804713.PDF#page=7)
also supports a February 28 return under the new
code. Never infer a tradable date from a registration
date. The lookup retains the original same-day name
and earlier missed title.

Use server Conda deepstock and [the offline reader](../../scripts/report_cn_monthly_shanghai_code.py)
with `python -B -m scripts.report_cn_monthly_shanghai_code --save`.
SHA-256 `0aa378265cc55a45a8b301dc8cebe5678904f7746705ef96e3d712b9f316b471`.
The directory and original market data are checked by
code. The physical wording is a separate receipt review.
