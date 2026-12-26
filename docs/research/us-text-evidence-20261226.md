# SEC development text evidence, December 26, 2026

Use periodic filings on their own clocks. Management discussion has
broader year-over-year text coverage than quarterly risk disclosures
in this selected sample. Historical 8-K role and departure markers
often occur without a direct grammatical connection in the narrow
templates checked here. Preserve the [failed Stage 1 results](sec-m3-development-20261224.md).
No label, eligibility, trial, price, outcome, score or holdout was
examined anew. No model inference, data subscription or order was initiated.

## H6. From a results release to two periodic originals

The [plan](us-text-plan-20261226.md) starts with the earlier
[200-event development sample](us-periodic-coverage-20261225.md).
Retain 17 unmatched events. For 183 exact fiscal ends, look for one
original report with the same issuer and form and an earlier report
end 350-380 days before the current one. Require earlier acceptance and
filing dates too. Two lack a match, one per form. No year-earlier tie.
The 181 pairs are a source check. They do not define an H6 event
universe, comparator strategy or rebalance rule.

The collection host retrieved 364 selected SEC originals, including the
two unpaired current reports. The [SEC access policy](https://www.sec.gov/search-filings/edgar-search-assistance/accessing-edgar-data)
and the existing contact, gate, two-request-per-second limit and cooldown
were retained. A separate data store holds the receipts, bodies and hashes.
All 364 had HTTP 200, complete HTML and matching inline XBRL form, CIK
and period. 30 identify more than one registrant, including four annual
and 26 quarterly originals. One registrant's presence does not attribute
every section exclusively to that company. Among the pairs, 166 have a
single registrant on both sides. None has a verified historical receipt.

### Coverage of comparable text

Use [Form 10-K](https://www.sec.gov/files/form10-k.pdf) Items 1A and 7
and [Form 10-Q](https://www.sec.gov/files/form10-q.pdf) Part II Item 1A
and Part I Item 2. The quarterly risk section can cover changes to a
previous disclosure. Missing or short text must not become a zero-risk
or no-change observation.

The reader omits hidden facts from visible text. It preserves block
boundaries, checks the target heading and the next item title and
distinguishes the two parts of a quarterly filing. Structural inspection
revealed page pointers in the contents, headings split over lines, and
repeated running heads. The reader checks pointers and nearby item
entries, allows split titles and rejects an ambiguous span even if
its last part appears usable. Seven originals exhibited this last
problem. The parser is a structural diagnostic developed on these
documents. It has no independently measured extraction accuracy.

A bounded section has a unique non-stub body and a recognized end.
"Long" means at least 200 alphabetic tokens on both sides, with
unchanged-risk wording excluded. Count these conditions on both originals.
The thresholds describe source coverage only.

| Paired reports | Annual | Quarterly | Total |
| --- | ---: | ---: | ---: |
| One comparator | 50 | 131 | 181 |
| Both sole registrants | 48 | 118 | 166 |
| Bounded management discussion | 48 | 124 | 172 |
| Long management discussion | 42 | 122 | 164 |
| Long discussion and sole registrants | 41 | 113 | 154 |
| Bounded risk section | 47 | 121 | 168 |
| Risk unchanged wording on either side | 0 | 85 | 85 |
| Long risk sections | 44 | 11 | 55 |
| Long risks and sole registrants | 42 | 10 | 52 |
| Both sections long | 41 | 11 | 52 |
| Both long and sole registrants | 40 | 10 | 50 |

Document-level lengths include the two unpaired originals. The median
counts on bounded bodies were 10,314 risk and 8,588 discussion tokens
on annual filings and 53 risk and 6,734 discussion tokens on quarterly
filings. Of 263 quarterly originals, 165 had unchanged wording in the
first 900 normalized characters of the risk body. In 31 of those,
the first 1,200 characters also contained a possible qualification,
such as an exception. 29 were short with reference wording and 18
were other short responses. 31 passed the length and wording screen.
The remaining 20 had missing headings, stubs or no recognized boundary.

A separate check kept the original results decision times. Of the 40
periodic reports that could pass the 8-K timing screen, all 40 had
earlier comparators, 34 had long discussion pairs, 14 had long risk
pairs, and 14 had both. Only 12 of the latter also had sole registrants.
The other 143 current reports miss the original screen. The matched
periodic filings can inform a separate analysis timed at their own
eligible dates. Never backfill them into the 8-K.

## H2. Explicit role wording

The [previous context reader](us-departure-context-20261225.md) verified
all 1,280 retained primary sections again, including the 11 shared-file
paths. [Form 8-K, page 27](https://www.sec.gov/files/form8-k.pdf#page=27)
distinguishes officer and director changes, appointments and other
matters. Item 5.02(b) can concern a director. A parenthesized letter can
also be a list item or a contract reference.

106 sections contain a leading (b), 158 have other leading letters only
and 1,016 have none. Separately, 133 contain an inline (b). An explicit
officer link uses a departure phrase attached directly to the job title
or the title next to a departure verb. The stricter pattern adds a
narrow English name template. An appointment match requires the same
line, a title, a term such as appointed or elected and at most 48
intervening characters without clause punctuation. The officer match
can include a future or hypothetical departure. A name pattern does not
verify the person, employer, cause or surprise.

| Retained grouping | Total | Leading (b) | Direct CEO or CFO | Name and title | Director link only | Appointment without direct officer exit |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| All | 1280 | 106 | 85 | 34 | 111 | 256 |
| Disagreement only | 168 | 30 | 8 | 4 | 47 | 17 |
| All disagreement hits negated | 163 | 28 | 7 | 3 | 45 | 17 |
| Termination or cause only | 354 | 16 | 18 | 3 | 11 | 67 |
| All such hits conditional | 94 | 1 | 7 | 1 | 1 | 18 |

The last two pairs of rows are nested. Columns overlap. Across the 85
direct links, 39 have CEO, 49 CFO and three both. Only 11 links and one
of the name templates occur inside a leading (b) block. A heading filter
would discard much of the grammatical evidence. These counts cannot
estimate precision, recall or false positives. A separate blinded
measurement review would need person, role, issuer, date, conditional
language and conflicting clauses. No new selection can follow from the
counts.

## Native checks

Use the quantitative host's `deepstock` Conda environment. The parser
used the existing lxml 6.1.3 and libxml2 2.11.9. Run offline with
`python -B -m scripts.capture_sec_periodic_pairs`,
`python -B -m scripts.report_sec_periodic_sections` and
`python -B -m scripts.report_sec_role_links`. Native capture is opt-in.
The structural report reparses every original and checks the offsets
and fingerprints against its retained digest. The local section index
contains offsets, counts and hashes. Individual events, names and raw
text stay on the collection host.

| Check | SHA-256 |
| --- | --- |
| Periodic retrievals | `57303864b44dc909f84369c599bc9b755e4f4840b3827d44a6c8225424ffe1f5` |
| Structural evidence | `c3faf5339d0513d73e17f1f53c8fa2fae18b3eafa3873c0c33b9c3e13a0cff07` |
| Original departures | `af80e6688a81eae9ae8cf759ded702e97c754e20e4a748f6a7e66986b354a48b` |
