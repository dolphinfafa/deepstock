# Page declarations at 36 repeated annual risk headings

December 28, 2026 in China. The [original 10-K page test](us-periodic-annual-pages-plan-20261228.md)
confirms 31 explicit page transitions between 33 adjacent
Item 1A headings. The two remaining transitions have no
intervening word and occur on the same declared page.
The retained [three ambiguous sections](us-periodic-annual-repeats-results-20261228.md)
stay outside the original direct match. No text was joined.

| Original document | Explicit breaks | Risk headings | Between headings | Same page, adjacent | Last heading to next item |
| --- | ---: | ---: | ---: | ---: | ---: |
| adm-20221231.htm | 113 | 8 | 7 | 0 | 0 |
| hig-20221231.htm | 221 | 14 | 12 | 1 | 0 |
| hig-20231231.htm | 228 | 14 | 12 | 1 | 1 |

All 562 declarations use an inline page break after an
element, each with a different position within its filing.
The projection and earlier block coordinates were
rechecked. A standalone numeric block precedes the closest
earlier break at all 36 headings. No page was inferred
from that number.

- ADM navigation points to the first heading, 722 visible
  characters into the page without whitespace. All seven
  continued headings begin at a declared page boundary.
- HIG navigation in both filings points to a page break.
  A contents marker precedes the first heading by 16
  characters. The second heading is on the same page,
  40 characters from the break. Each of the twelve later
  occurrences follows a distinct break and a contents
  marker. In 2023 the printed end at Item 1C follows a
  further break by 16 characters. In 2022 the printed
  end at Item 2 is still on the last risk-heading page.

The declarations corroborate repeated page headers.
They cannot establish a unique section for every filing.
The original 20 combined checks, family status and holdout
remain unchanged. This reading made no SEC requests.
Run under Windows Conda deepstock with
`python -B -m scripts.report_sec_periodic_annual_pages --save`.
Proof `3409f72fc4d818b84500405563342d8f98885833216d19a20dfb879bccf09008`.
