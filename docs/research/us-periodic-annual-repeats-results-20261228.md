# What repeats in the three unresolved prior-year risk sections

December 28, 2026 in China. The [fixed review](us-periodic-annual-repeats-plan-20261228.md)
rechecks only the three SEC originals marked unbounded in
the [annual navigation review](us-periodic-annual-navigation-results-20261228.md).
Each has a single apparent final candidate. Reading that
fragment would omit many intervening paragraphs. The
original exclusions are retained.

| Original report | Headings | Earlier heading followed by another Item 1A | Exact start link | Printed end | Link to exact printed end |
| --- | ---: | ---: | --- | --- | --- |
| adm-20221231.htm | 8 | 7 | First | 1B | Yes |
| hig-20221231.htm | 14 | 13 | None | 2 | Yes |
| hig-20231231.htm | 14 | 13 | None | 1C | No |

All links tested are internal to their own filing.
There are no intervening different numbered items on
these sequences under the original heading rules. No
other form, portfolio or outcome was read.

- The ADM source has a first split title followed by
  seven continued titles. A link from earlier in the
  filing goes to the first occurrence. The earlier
  intervals contain 465 to 815 word tokens each. The
  final interval has 561.
- In both HIG originals the first occurrence is followed
  by another Item 1A with zero intervening words. Thirteen
  occurrences each follow contents markers. The sole
  navigation target precedes the first by 16 characters
  and the second by 40 without whitespace. Each report
  has twelve further nonterminal intervals with at least
  850 word tokens. The last intervals contain 571 and
  844 words respectively.
- The 2023 HIG link for 1C is 16 characters before the
  actual printed heading. The later match for Item 2
  is 6,527 characters beyond the candidate end. Neither
  verifies the end of the risk item. The other two exact
  end links cannot repair ambiguity at the start.

No heading was removed and no fragments were concatenated.
Retain the 106-document population and 20 comparisons under
all checks. Replay offline on the quantitative computer
under Conda deepstock with
`python -B -m scripts.report_sec_periodic_annual_repeats --save`.
Result `8f8822d89be2f8db0086691fd85d2ba7057af717d19d8e4722da3b5425e80e98`.
