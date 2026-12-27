# SEC amendment references and first-event uncertainty

December 28, 2026 in China. The seven linked 8-K/A filings
each have support from a date or an accession link in the
primary document. Of 38 without a recorded parent, 35 explicitly
cite at least one original filing date. Two of those cite **two
originals each**. A unique parent is not implied.

## What the pilot could see

Reopen the [45 original link decisions](us-live-groups-results-20261228.md)
under the [boundary plan](us-live-amendments-plan-20261228.md).
Verify headers, CIKs, acceptance, public time, first observation,
completion and original link time. The 135 headers at these
issuers cover the closed operating sample only. Prior forms here
must have been accepted no later than the amendment.

| Cases | Amendments | Earlier reporting period | Has a prior original | Same period | Shared non-generic item | Both |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Linked | 7 | 2 | 7 | 7 | 7 | 7 |
| Missing | 38 | 32 | 19 | 1 | 9 | 0 |

The 19 have 40 distinct prior originals, 48 candidate uses.
Among the six unresolved amendments with a period in the
observed range, five have some prior filing, one has a period
match and three have a shared item. No incomplete prior header
can explain any missing link. A period before the first daily
index does not establish an earlier filing date.

## Independent original references

Under the [fixed primary plan](us-live-originals-plan-20261228.md)
the quantitative computer received 45 free sequence-one
documents from the SEC for 43 issuers. All 1,740,320 bytes of
decoded body text were verified offline. The separate receipts
run from 17:05:03 through 17:06:17 UTC on December 27. No
observation or link was backdated. No paid data, exhibits,
trading, model calls or recurring job.

Use [reviewed clause positions](../../scripts/report_us_amendment_references.py)
bound to the precise queue and receipts. Keep the form, verb,
date, whole text and context digests. Distinguish earlier
amendments, unrelated dates, report dates and original filing
verbs. Reported or dated alone is insufficient. Count an SEC
accession directory reference separately. It may point to an
exhibit. These finite annotations have no automatic authority
over later documents.

| Evidence | All | Linked | Missing |
| --- | ---: | ---: | ---: |
| Explicit filing date in primary | 41 | 6 | 35 |
| Two explicitly cited originals | 2 | 0 | 2 |
| Total explicit filing dates | 43 | 6 | 37 |
| Filing date before Dec 4 | 34 | 0 | 34 |
| Filing date within Dec 4-23 | 9 | 6 | 3 |
| Prior original at that date and CIK | 9 | 6 | 3 |
| Same item and period at that date | 6 | 6 | 0 |
| Reference to recorded accession | 5 | 5 | 0 |

Four linked primaries supply both the date and the accession.
The remaining three have one of those checks. Three in-window
date matches on **two** unresolved amendments have a shared
item but a different period. One names two dated originals. The
other has a separate same-period candidate without that item.
[Check their original documents](us-live-filing-checks-plan-20261228.md)
before drawing any conclusion. Of the 43 explicit dates, only
10 equal the amendment report period, six precede it and one
falls on a closed EDGAR day. Preserve the claim without correcting
it. No lookup into historical strategy data.

## How far the left edge can matter

[Replay the group rule](../../scripts/report_us_live_amendments.py)
at the original public times. For each issuer and primary event
type, start unanchored or place a possible active original one,
two or three EDGAR business days before the window. A repeat
does not extend an anchor. Advance all four traces through every
observed original, including startup and deferred rows, before
counting the selected slice. Allow each group its own consistent
initial state. Sum per-group extrema, keeping common dependence
within groups. The extrema are sensitivity bounds under these
assumptions. They are not counts of inferred historical events.

| Original links | Count | First | Sensitive first | Sensitive repeats | Low | High |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| All | 1,389 | 1,355 | 277 | 9 | 1,085 | 1,355 |
| Startup | 80 | 80 | 80 | 0 | 0 | 80 |
| Deferred | 68 | 67 | 13 | 0 | 54 | 67 |
| Included | 1,241 | 1,208 | 184 | 9 | 1,028 | 1,213 |
| Included with 2.02 | 160 | 159 | 35 | 0 | 124 | 159 |
| Included with 5.02 | 626 | 614 | 97 | 5 | 519 | 617 |

The last two slices can overlap. 1,024 of 1,208 included first
classifications remain first under every tested initial state.
Seven changes can propagate beyond the initial exposed interval.
The 35 included orphan amendments remain separate. No original
clock, admission, historical availability claim, outcome or
research trial changed.

## Reproduction on the quantitative computer

Use Conda deepstock and run the following modules offline with
`--save`. The [collector](../../scripts/capture_us_live_amendments.py)
requires a complete receipt set by default. Never use the online
flag for a replay.

| Module | SHA-256 |
| --- | --- |
| `scripts.report_us_live_amendments` | `57bca08a8c474a28469a6d44b7588a554cef2c7632789ee50d22eada3c832e21` |
| `scripts.capture_us_live_amendments` | `2f2f71946368d683f0c928873c1d0842265e59073b7def5e396ef5ce0f8b0e76` |
| `scripts.report_us_amendment_references` | `7733d2e486b2b72b10870f71c79663caea76ae9b316acd58c08876b82097fea7` |
