# SEC decision-time evidence across 200 events

December 27, 2026. The [full reconciliation](us-joint-gaps-plan-20261227.md)
keeps four original cases. A supplementary spacing check adds
one. A separate two-table control adds one more. **No case has
a verified historical arrival.** The result is a bound on the
available documentary evidence. Both failed trials, A4, the
decision rule and the sealed sample remain unchanged. No return
calculation, new acquisition or strategy change.

## Which comparisons agree

Count an accession once and retain every separately registered
duration. The original filings cover 174 CIKs. Of 200 events,
183 have a mapped 10-Q or 10-K, 40 have a possible current
filing at the decision and 38 also have a release minute. The
[filing-day control](us-filing-day-results-20261227.md) and
all earlier SEC and distribution intervals replayed. Seventeen
unmapped and 143 late filings remain outside the forty.

| Disjoint accounting source | Supported events | Also a signed, timed page | Also a possible current filing |
| --- | ---: | ---: | ---: |
| [Original](us-primary-issuer-results-20261227.md) | 37 | 35 | 4 |
| [Empty display cells](us-spacing-publication-results-20261227.md) | 9 | 8 | 1 |
| [Other table layouts](us-markup-rejections-results-20261227.md) | 5 | 3 | 0 |
| [Partial disclosures](us-incomplete-cells-results-20261227.md) | 2 | 2 | 0 |
| Events | 53 | 48 | 5 |
| Distinct CIKs | 48 | 44 | 5 |

Of the nine spacing comparisons, eight are new relative to the
44 events with two readable EPS years in any duration. All nine
are new relative to the 37 accounting passes. Intuitive Surgical
(index 1) had a quarter without a matching earlier 10-Q. Its
annual pair now passes both comparisons. There is no double
count or substitution of a 10-K for a quarterly original.

The [Honeywell diagnostic](us-assuming-dilution-results-20261227.md)
still misses the cutoff. The [separate repeated-table check](us-repeat-publication-results-20261227.md)
has a timely Jacobs display. Keep both alternatives outside the
table. The same report also shows why a day-only signed IFF PDF
leaves the minute unresolved. Preserve all [seven events with
notice or amendment leads](us-amendment-calendar-results-20261227.md),
including changes of subject and later filings.

## Account for all forty possible periodic clocks

There are 35 issuers among these forty. The first applicable
reason gives one row per event in the table. Other warnings,
both EPS concepts, mapped form, prior-year statuses, accession
and the original clock evidence remain in the register.

| Controlling condition | Events | Zero-based indices |
| --- | ---: | --- |
| Multiple registrants | 5 | 14, 89, 132, 161, 192 |
| No published minute | 2 | 30, 85 |
| Supported by the three sources | 5 | 65, 120, 129, 186, 188 |
| Table on another page without the notice minute | 2 | 34, 139 |
| Prior negative signs split between cells | 1 | 81 |
| Earlier duration or statement | 1 | 7 |
| Earlier amendment | 1 | 55 |
| Missing unique periodic signed concepts | 2 | 78, 185 |
| No cells under the original mapped form | 16 | 8, 11, 54, 63, 88, 93, 95, 111, 116, 121, 138, 145, 152, 158, 165, 175 |
| Incomplete exhibit | 2 | 35, 137 |
| Conflicting exhibit | 1 | 40 |
| Layout rejection | 1 | 60 |
| Repeated tables on one exhibit | 1 | 124 |

The five source intersections leave 10,800, 4,249, 10,800,
10,800 and 8,904 seconds in index order. Jacobs leaves 6,463
seconds under its separate repeated-table control. Together
these are six distinct issuers. All are retrospective checks.
The sixteen absent cases can include exhibits that report only
diluted EPS or use a different structure. The classification
cannot establish the absence of results in other formats.

Replay `python -B -m scripts.report_sec_joint_gaps --save`
in Conda `deepstock` on the quantitative host. The [offline
audit](../../scripts/report_sec_joint_gaps.py) verifies the
earlier 200 accession records, documents, mapping controls and
supplementary receipts. The full result has SHA-256
`f0366080bfeadbcb18e5796e56dd4569a854eacfa85da45bcedd3a718eee348f`.
