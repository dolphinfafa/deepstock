# All fixed printed balances against the two original rates

December 28, 2026 in China. [Plan](cn-control-fixed-balances-plan-20261228.md)
and [source statements](cn-control-issuer-balances-results-20261228.md).

The two hosts compared all 14 endpoints using integer
cross-products and exact interval membership. Several
statements reprint the same balance. All previously
available tests agree. No date hit a half-increment
boundary. The four-place sensitivity check on the
second rate gives the same counts as six places.

| Population | Positive days | Tushare | BaoStock | BaoStock with any strictly earlier printing in these tables |
| --- | ---: | ---: | ---: | ---: |
| All | 402 | 218 | 284 | 175 |
| Different rates | 153 | 42 | 108 | 0 |

Of the 284 positive dates with a BaoStock match, 278
have several matching endpoints. All 108 disputed matches
have several. Two stretches explain this timing concern.

- January 2 through March 10, 2014 covers 43 positive
  days. The 2013 closing agrees with the second rate.
  It is printed in file 63868852, page 36, on April 19,
  then in two later openings. This adds 43 matches to
  the first comparison.
- December 31, 2014 through April 15, 2015 covers 65
  positive days. The December 2014 closing agrees with
  the second rate. File 1200883399, page 36, was published
  on April 22. The August 26 statement repeats it.
  The first matching observed current balance after
  that sequence is on April 23 after five zero days.

The two native searches through the 101 selected documents
also looked for restricted and unrestricted digit strings,
with separator and boundary checks. The first joint hits
for those closings in the selection are the two reports
above. Numeric collisions, derived values, unrelated
publications, earlier announcements outside the selection
and unobserved vendor versions remain possible.

A later match indicates a risk to historical timing.
It does not date a vendor revision or certify an erroneous
observation. The [release tests](cn-control-availability-results-20261228.md)
cover further balances. Keep both histories unchanged.

## Receipts

Run the quantitative and server modules respectively with
`--save` in Conda deepstock. Comparison digests stay private.

- `scripts/cn_control_fixed_balances.py`
  `89e7f426c3b42a3e73a0f86e7aa3962bf03d787a8d4d2482412ecde96a90d330`
- `scripts/report_cn_control_fixed_balances.py`
  `f89151efd28561ece03eb10d6a5dba12b5e4e77301ef8c2ca77136e7e3154390`
