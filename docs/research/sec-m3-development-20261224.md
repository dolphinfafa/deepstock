# SEC 8-K event study, December 24, 2026

**Neither tested hypothesis passed any of the eight individual Stage 1
checks.** H1 and H5 are descriptive only under the [pre-return power
decision](sec-power-decision-20261224.md). The required four evaluations
are incomplete. No formal week-6 continuation or retirement decision,
family pass, holdout test, new variant or trading authorization follows.

The [December 25 calendar review](sec-edgar-calendar-20261225.md) identified
two mapped events with different decision dates under the corrected EDGAR
calendar. Neither accession was in the selected H2 or H3 files. One H2
random control window has different eligible dates. The null statistics
below describe the original run only. No new draws or trials were made.

## Development results

The window is January 2015 through December 2024. The clean quantitative
node ran `v1_horizon` once per eligible hypothesis at `b93b656`. The
verified A4 lag is 30 minutes. The 40,519 mapped events came from the
registered historical membership capture. Each null used 1,000 draws.
Returns below are mean direction-adjusted abnormal returns per priced
event in basis points over the registered horizon. They are distinct
from a portfolio return.

| Measure | H2 abrupt management departures | H3 earnings reaction tails |
| --- | ---: | ---: |
| Priced events | 1,275 | 4,703 |
| Entry-date clusters | 986 | 1,360 |
| Gross mean, bp | 19.93 | 7.27 |
| Twice base cost hurdle, bp | 41.98 | 41.98 |
| Net base mean, bp | -2.64 | -13.58 |
| Net stress mean, bp | -27.05 | -38.45 |
| Base clustered t | -0.222 | -1.887 |
| Two-sided p before family control | 0.8245 | 0.0592 |
| Pseudo-event 95th percentile, bp | 2.39 | 23.02 |
| Pseudo-event empirical p | 0.1269 | 0.1918 |
| Positive yearly folds | 5 of 10 | 5 of 10 |
| Calendar-time six-factor alpha t | -0.038 | -1.467 |
| Top 1% trimmed t | -1.485 | -4.596 |

H2 selected 1,283 of 12,773 Item 5.02 events. Three could not complete
the holding window and five had insufficient beta history. The rules
found 101 documents without the required section and no missing texts.
One priced position met the terminal condition. Applying the adverse
terminal haircut at stress costs gave -29.40 bp against -27.05 bp using
the last close. H3 had no terminal events. The calendar-time cash book
skipped zero H2 and 1,105 H3 entries under its separate capital rules.
Event-level statistics retain all priced events.

## Independent count check

The planning calculation used 20% of the 21,145 Item 2.02 candidates,
or 4,229. Historical quantiles do not impose a fixed quota on later
events. The original evidence key and report mistakenly called this
estimate an upper bound. That label had no effect on the selected
sample, the minimum of 225, the horizon or any decision criterion.

The reaction window was available for 21,112 events. Thirty lacked a
beta, one lacked a complete reaction window and two were outside the
allowed dates. Of these 21,112, the first 261 had insufficient eligible
history. An independent chronological check inserted each reaction into
a sorted history only when it ended at least five sessions before the
new entry. With at least 200 such observations, linear interpolation
gave the prior 10th and 90th percentiles. Of 20,851 eligible observations,
2,311 were in the upper tail and 2,392 in the lower tail. The combined
share was 22.56%. No observation equaled a boundary.

All 4,703 keys, entry dates and directions matched the retained H3 file.
The check read only identification, date and direction columns from the
stored output. It produced no new trial. Separately, both result files
reproduced the gross, base and stress means, clustered t statistics,
p-values, scope, status counts and ledger results. No entry or priced
exit crossed the development boundary. The ledger digest remained
unchanged. The final report was written at 15:20:26 UTC and verified
by 15:34:43 UTC. Exit 5 is the documented incomplete family outcome.

## Evidence retained on Windows

Private files stay under `artifacts/research/us_sec_event_history`.
The run directory is `m3-20261224T120538Z`. The ledger contains exactly
two Stage 1 rows. Neither row has a rerun reason.

| Evidence | SHA-256 |
| --- | --- |
| LF-normalized policy | `892c8a8db9a4dc9cfd688293bf5d5831375bffba8b025dbfaaf40f90f3c2c106` |
| A4 replay | `70c4aac486d4e9bc3d064db539aff66a9ec9eb25375727187dfeeb5dfad56e31` |
| Events | `7750a45a665bdc320de90040328d936a2f8abca85b987f1b2e9410ef158aaf52` |
| H2 event results | `4d087c158d0c590c6e28f8dfa8c32e693999fa03228b58f71a1c2271a3831b44` |
| H3 event results | `099bef508dd0a12cd350df3dd5cf82001e27550f6cffbb3cd5467198791476d8` |
| Report | `de4d88f536189c0dc82b11b3596f830035dfe6103186132295944d8c604c531b` |
| Ledger | `b161e27a50e635bd2fdf3f629f39ae7ceeec20bda9bb128c990d14fc1ab6a316` |
| Last ledger row | `31270414e9f29bbdc48b6558d0cc9b70ec998a7d1a45669ecedea38c9d7e9bfc` |
