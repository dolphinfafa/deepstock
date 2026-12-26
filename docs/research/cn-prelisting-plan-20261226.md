# Income histories outside regular filing dates

December 26, 2026. [Original issuer defects](cn-filing-review-20261225.md#other-unresolved-histories)
include 11 competing exact-date keys across ten listings, three
nonstandard periods and four empty histories. The exact ordered
exception set has hash
`12197d7e370ab4593bdb5a937d1bc555df5f1d1dea8867c91d76fb3cbb4b7346`.
The existing type 5 archive has no observation on any of the 14
exceptional periods. The same-date type 4 records can point to
competing amounts too.

- Reproduce the registered 11, three and four directly from the
  immutable archive. Check each competing amount and its date against
  the two supplements without assigning precedence to a current update
  flag. Preserve earlier listing identities and the four empty
  histories, including any nonempty supplemental comparison history.
- Check exact use of a term at each of the original 108 month-ends,
  distinguishing age, same-day exclusion and a later filing superseding
  the original observation. A rejected history remains rejected even
  when another parser could skip an anomalous period. No decision
  or factor will be evaluated.
- Examine the three conflicts dated immediately before listing for
  002607.SZ, 002640.SZ and 603579.SH using their actual listing notices.
  Check prior interim columns separately from current interim amounts,
  full precision separately from rounded descriptions, and parent net
  income separately from group or non-recurring results. Inspect all
  three even if both competing values appear in the same document.
  The [initial listing search](cn-issuer-listing-plan-20261226.md)
  covers only 002607.SZ as a selected case. Retain any additional
  searches separately. Keep remaining older conflicts and irregular
  periods distinct from exact listing disclosures.
- The original failed admission, exact-date conflicts and holdout
  restrictions remain unchanged. No additional subscription or
  provider change is needed.

## Original disclosure replay, December 27 in China

Run `conda run -n deepstock python -B -m scripts.report_cn_prelisting --save`
on the server. The retained exception register has SHA-256
`0be053d68bac44e2e23358d43bf49c52d0421d532862a9b87474fdd11d1574d8`.
Both an independent period calculation and the original component flags
identify the same six dates. All six involve the previous comparable
interim and are less than 365 days after listing.

| Issuer | Disputed prior period | Uses at month-end | Same-day type 4 |
| --- | --- | --- | --- |
| 002640.SZ | Sep 2010 | Dec 2011 to Mar 2012 | Both amounts |
| 002807.SZ | Jun 2015 | Sep 2016 | None, later or earlier dates differ |
| 603579.SH | Sep 2015 | Jan 2017 | One amount |

The other 538 key and active month combinations do not use the
disputed term. This includes 002607.SZ, for which both values also
appear in its same-day type 4 record. The 11 keys involve ten securities.
No type 5 value matched a period. The filing history validator rejects
three issuers outright for May or August dates, affecting two active
month-ends of 003017.SZ before its first anniversary. Neither supplemental
series has any raw row for those three irregular periods, even before
applying the normal quarter filter. All four empty histories ended
before the first cutoff. Seven type 4 rows were found for 600631.SH,
without an original or a type 5 history. No amount was selected.

Extend the issuer check to the only additional security with an active
conflict, 002807.SZ. Its earlier conflicting release was on December 21,
2015. Keep its September 2016 listing notice as a later comparison.
Reuse the two original search windows for 002607.SZ and 002640.SZ.
Query separately for the twelve days through listing for 002807.SZ and
603579.SH. Retain these searches outside the 362-session population.
The disclosure validator, source versions and data admission are unchanged.
