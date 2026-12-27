# Identifying the issuer from an 8-K before using later evidence

December 27, 2026. Of the 44 events with [two years of EPS in
the exhibits](us-exhibit-only-results-20261227.md), 42 have a
single matching registrant on the 8-K itself. **The two multiple
registrants can already be detected at the original filing.**
Neither a common context identifier nor the single CIK in the
sample identifies every registrant of a joint filing.

## Primary audit

The [fixed plan](us-primary-issuer-plan-20261227.md) uses the
200 original development events from 174 issuers. Reopen each
8-K primary on the collection host. Verify the expected document
URL, bytes, status and timestamp. Use the retained attachment
names and versions without reading their financial content,
publication clocks or subsequent filings at this stage.

The [two independent HTML readers](../../scripts/sec_primary_issuers.py)
agree on the DEI form and CIK facts, including hidden metadata,
and their context references. Both read 628 separate contexts.
All contexts of each filing use the sampled CIK in their entity
identifier. Yet 10 primaries report multiple distinct CIKs in
DEI. The other 190 have a single explicit matching registrant
and unambiguous context evidence. A single context identifier
cannot overrule a conflicting or additional DEI registrant.

The 198 primaries with retained exhibits have direct destinations
for all 263 filenames. Of these, 119 occur more than once. Preserve
the two events without attachments. Check literal relative links
or the exact SEC directory for the issuer, accession and file.
Reject a different host, query, path traversal or a base rewrite.
This checks the retained set only. It cannot prove that other
documents never existed.

## Inline style check

The initial reading found 199 visible Item 2.02 labels and 262
links outside suppressed markup. Reinspection identified a zero
font size on an ancestor at index 156 and a positive ten-point
size on the inner span. The [separate second reading](../../scripts/report_sec_primary_issuers.py)
allows an explicit positive pixel or point size to override an
inherited zero. Keep an explicitly suppressed subtree excluded
throughout. Both readers now find all 200 labels and 263 links.
Only index 156 changes, including the visibility of its document
type. It is outside the 44. Preserve both passes. These are
inline markup checks without external stylesheets or rendering.

## Comparing the same 200 events

The [frozen timing comparison](../../scripts/report_sec_primary_windows.py)
uses the first primary digest. It does not infer a fiscal duration
from a later source. Across 44 events, the 57 separately dated
quarter or annual pairs all use a directly linked exhibit and a
primary with a visible Item 2.02 label. Thirteen events have both
durations. All 39 with matching later figures and all 37 meeting
both accounting checks have one primary registrant. Two other
single-registrant pairs have unresolved filed concepts. The
remaining unmatched duration readings stay separate. No fourth
quarter was inferred.

| Evidence | Events | Issuers | Time remaining at original decision |
| --- | ---: | ---: | --- |
| Original attachment has both concept pairs | 44 | 39 | At least 1,200 seconds under the original SEC bound |
| Both years meet the separate accounting checks | 37 | 33 | Median SEC margin of 10,800 seconds |
| All four figures and a minute on the same public page | 35 | 31 | Joint median above 8,940 and at most 9,000 seconds |
| Also a possible current periodic filing | 4 | 4 | Shortest interval of 4,249 seconds |

Among the 37 there are 36 [publisher minutes](us-publisher-times-20261227.md)
and 35 matches for all four signed cells. For these 35, use
the later of the existing SEC bound and the publisher minute
after the original allowance. SEC is limiting in 28, publication
in three and order remains unresolved in four. The smallest
interval is 20 minutes at index 136. Two leave 30 minutes or
less. The [current filing bound](us-filing-day-results-20261227.md)
reduces the interval in every one of the four possible joint
cases. Each case has a narrower interval than its two-source
comparison. The other 31 lack confirmation by that document
at the original decision.

The groups are retrospective evidence sets, without a change in
decision clocks, acquisition or admissibility. No document has
[verified historical arrival](us-observed-clocks-results-20261227.md).
Do not use future accounting confirmation to select an earlier
event. Both failed trials, A4, the fixed decision rule and sealed
sample stay unchanged.

## Reproduction

Use the quantitative host's deepstock Conda environment offline,
after the existing [attachment runs](us-exhibit-only-results-20261227.md).

- `python -B -m scripts.report_sec_primary_issuers --save`
  gives `1dbf96d8bf0f65e28a0dfc689d5eab16e25fd8acf477e3f3dffbad0328a01afe`.
- `python -B -m scripts.report_sec_primary_issuers --recover-size --save`
  gives `948cfaa220adf9a38a5abefe42c646d8e237412dfc340d0ee7e82d77f9daf514`.
- `python -B -m scripts.report_sec_primary_windows --save`
  gives `5435a6bda6abc4a1bf7f8aacb9368f91197d3e0b3e101744a7b724f76607d414`.
