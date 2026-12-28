# Bounded secondary activity check

December 28, 2026 in China. The
[remaining date plan](cn-control-secondary-plan-20261228.md)
gives the following exact scope using the original
comparison fields. All positive days also have active
secondary flags. The 103 other days stay outside the
supplement. Ignore no earlier comparisons.

| Security | Calendar | Positive | Existing | Missing | Requests | First |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 002357 | 238 | 238 | 1 | 237 | 2 | 123 |
| 002358 | 238 | 224 | 1 | 223 | 3 | 123 |
| 002563 | 489 | 487 | 219 | 268 | 3 | 68 |
| 002564 | 489 | 402 | 133 | 269 | 20 | 68 |
| Total | 1,454 | 1,351 | 354 | 997 | 28 | 382 |

Use the [original source and field definitions](cn-turnover-controls-plan-20261227.md)
on the development server in the deepstock Conda environment.
Verify the four initial requests before the remaining 24.
At most 174 rows for any request and 997 additional
issuer-days in total. At most 1 MiB for one stored response
before compression. Preserve the free-space reserve and
serial daily status lock. Keep the pinned local SDK and
at least one second between requests. Do not retry a
rejection, failed validation or ambiguous response. Stop
on a previous unsuccessful attempt. Count missing rows.
Do not read any 2021 or later market observations, outcomes,
orders or ranks. No fee or service change.

- Inventory SHA-256 `0cc843684d6d65aa6931c5921d07372d2fbb0df421c0571e41ff8a39d1ec8459`.
- Request list SHA-256 `57f2b6821558e89be5dc39c21657dd671dd1af2033fa8cb7b272244ce1379cfa`.
