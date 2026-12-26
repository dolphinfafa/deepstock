# Follow-up to the independent C1 disclosure replay

December 26, 2026. The [independent lookup](../../scripts/audit_cn_statement_timeline.py)
reproduced the 3,694 preliminary cases using the same strictly earlier
date, issuer, period and signed amount, without using the original
vintage implementation. A priority replay left 144 inadequate observations.
105 have reviewed original copies on or after the cutoff. Of the other
39, there are 23 uses of two earlier annual originals, three uses of
a pre-listing comparison and 13 uses of nine 2019 annual reports with
no earlier check. Keep them separate from the old listing histories.

In 420 additional issuer-months the missing part had passed the latest
copy check and all originally available components stayed unchanged,
but a later comparative contradicted one of the resulting components.
Inspection of disclosure keys alone showed these were all prior interim
amounts at the next year's equivalent disclosure. The 114 dated
comparisons span 63 issuers, 35 March, 34 June and 45 September periods.

Before looking at any new documents, freeze these two sets together
at `129a54644855fb9763a5dd572ac8fdb921db206835635b04ab1fe91016328869`.
Retain the 432-issuer audit as the source. No selection based on prices
or outcomes. This is a follow-up to a selected set, without any estimate
of population prevalence.

1. For the nine annual questions check the issuer and full-year
   [public directory](https://www.cninfo.com.cn/new/index) through
   December 2020. Check the full report, original date, any earlier
   dated summary, relevant prior postponement notices and any gaps.
   Distinguish a late original from a missing provider version. A late
   report cannot supply an earlier observation.
2. For all 114 observations require a matching historical code, form,
   period and provider disclosure date in the original directory.
   Check the signed current YTD and previous-year comparative in the
   same document. Keep before and after columns and the actual date
   of the original prior amount. Inspect the earlier original at the
   earlier provider date separately. Preserve missing or competing
   documents, ambiguous tokens, page locations, precision and warnings.
3. Compare exact amounts as integer fen and keep arithmetic,
   column semantics and simple token matches separate. No modification
   to original dates, status, admissions, trials, charges or holdouts.
   Use public sources only and retain raw responses on the evidence host.
