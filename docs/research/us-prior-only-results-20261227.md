# EPS checks using only the release and earlier original filing

December 27, 2026. **All 37 previously confirmed events, from
33 issuers, can be identified independently of the current
periodic filing in this fixed sample.** The event sets coincide.
There are no additional matches under the original exhibit rule.
The earlier filing checks the year-ago column. It cannot certify
the newly reported EPS, its delivery time or an investment result.

## Independent inputs

Follow the [earlier-only plan](us-prior-only-plan-20261227.md).
The historical comparison was already known. This is a test of
evidence dependencies in an existing sample, with no new trial.
Keep the original 200 development filings, the 44 with both
[dated EPS columns](us-exhibit-only-results-20261227.md), and
every duration. The repeated-location diagnostic stays separate.

Take the CIK and period from the 8-K and its retained exhibit.
Filter the local 2022-2024 submissions for an exact prior end
and the same duration. Require a filing day strictly earlier than
the 8-K acceptance date in New York and acceptance plus 30 minutes
strictly before the 8-K acceptance instant. An earlier amendment or
a second original blocks a unique comparison. Neither occurs in
this set. A current 10-Q or 10-K plays no role in this search.

| Original exhibit comparison | Quarterly | Annual | Total |
| --- | ---: | ---: | ---: |
| Displayed pairs | 43 | 14 | 57 |
| Earlier original missing under the rule | 14 | 0 | 14 |
| Earlier SEC original retained and verified | 29 | 14 | 43 |
| Multiple registrants | 1 | 1 | 2 |
| Unresolved accounting amounts | 1 | 1 | 2 |
| Duration outside the independent limits | 1 | 0 | 1 |
| No common visible earnings table | 1 | 0 | 1 |
| All checks pass | 25 | 12 | 37 |
| Of which strict exhibit markup passes | 11 | 8 | 19 |

Report the first reason for each rejected comparison. Fourteen
missing quarterly reports occur in 13 events with two durations
and one quarterly-only event. No annual filing substitutes for
a quarter. No fourth-quarter values are derived. The 43 earlier
originals contain 86 concept checks. The two standardized facts
are unresolved for two pairs. All 82 separately comparable signed
amounts agree, including cases with other reasons for exclusion.
Unique numeric agreement alone cannot resolve issuer identity,
duration or a missing table.

Require the original periodic DEI identity, period and form,
the same context duration and issuer for both concepts, the
registered accounting taxonomy, USD per share, a common visible
earnings table with distinct labels and matching printed signed
cells. The interval between the two displayed ends is 364 days
for six passing events, 365 for six, 366 for 22 and 371 for three.
Even after allowing 30 minutes, the shortest earlier SEC
acceptance lead among these events is 28,992,097 seconds.
This is a metadata interval, with no measured delivery at the time.

The [repeat-only event](us-repeated-exhibits-results-20261227.md)
also has an earlier original. Both signed amounts agree. Its two
tables still represent only one event and it still needs the
empty-control rule. This case is outside every count in the table.

## Later checks kept separate

Freeze the earlier evidence before opening the
[retrospective register](us-primary-issuer-results-20261227.md).
All 37 are among the 39 originally confirmed attachments. They
coincide exactly with the 37 two-year accounting passes. Of
these, 35 also have four signed publisher figures and a printed
minute. Four could additionally have the current periodic filing
under the original timing bounds. The other 33 need no current
filing to check the older column. They still lack a timely
current-period accounting confirmation under those bounds.
Preserve the original clocks, [delivery limitation](us-observed-clocks-results-20261227.md),
failed trials, remaining holdout restrictions and strategy rules.

## Reproduction

Run these three offline steps in the deepstock Conda environment
on the quantitative computer, in order. Only the third opens
the later comparison register.

1. `python -B -m scripts.report_sec_prior_metadata --save` fixes
   [metadata](../../scripts/report_sec_prior_metadata.py)
   `73e58f2ba5d60c2eee5ab99f90ba3d9cef86809c4e75de12a56cbd1c6fdb924f`.
2. `python -B -m scripts.report_sec_prior_readings --save` verifies
   [the originals](../../scripts/report_sec_prior_readings.py)
   `858e84432aeb5c195144988591d08787436c795283d178c01153e85cd820751d`.
3. `python -B -m scripts.report_sec_prior_control --save` reproduces
   [the overlap](../../scripts/report_sec_prior_control.py)
   `9f73624730c5454cd7b5b8c73b2bf1880df2e64f74f8629da61f68dcaab2b6a0`.
