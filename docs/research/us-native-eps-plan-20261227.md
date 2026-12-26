# Periodic EPS in the original SEC submissions

December 27, 2026 in China. Extend the [200-event feasibility sample](us-text-evidence-20261226.md)
to the fundamental data needed for the [historical study](us-sec-event-research-plan-20261208.md).
Check the same 364 retained primary documents and 181 year-earlier pairs
offline on the quantitative host. No company facts snapshot, estimates,
new collection, language model, trading trial or additional data service.

1. Verify hashes, acceptance, filing day, retained receipt, issuer,
   form and end of period. Use the [inline filing](https://www.sec.gov/data-research/structured-data/inline-xbrl)
   for each accession. A [calendar frame](https://www.sec.gov/search-filings/edgar-application-programming-interfaces)
   can reflect a later filing for an approximate calendar period. Never
   substitute it. Retain combined filings separately even where a fact
   points to the correct registrant.
2. Check standard US GAAP `EarningsPerShareDiluted` and
   `EarningsPerShareBasic` individually. Require an exact SEC CIK,
   consolidated context without segments or scenarios, a duration,
   exact period end and USD divided by shares. Do not combine basic
   and diluted EPS. Exclude issuer extensions, adjusted EPS and custom
   share-class assignments from the standard check. Show exclusions.
3. A 10-Q requires a quarter of 76 to 105 days inclusive. A 10-K
   requires an annual period of 350 to 380 days. Keep every annual
   result separate. Never infer a fourth quarter or divide a cumulative
   number. Preserve differing durations, missing values and nil.
   Apply the [inline amount rules](https://www.xbrl.org/Specification/inlineXBRL-part1/REC-2013-11-18%2Berrata-2026-07-14/inlineXBRL-part1-REC-2013-11-18%2Bcorrected-errata-2026-07-14.html)
   for recognized formats, scales and signs. Keep precision metadata.
   Require unambiguous signed decimals. Do not choose among different
   values, period starts or unsupported representations using frequency.
4. For each paired prior period compare the value in its retained
   earlier primary document with the comparative value presented in
   the new one. Require identical full start and end dates and facts
   in both documents. Record identical and different values, absent
   comparatives and conflicts. An apparent change alone cannot establish
   a restatement or a data error. Retain each on its own clock.
5. Report current, prior and comparative availability across all
   events and the original 40 possible timing matches. Preserve all
   unresolved cases. Use the original strict decision boundary and
   keep the 30-minute allowance. A historical filing does not prove
   contemporary receipt, parsing latency or the first public EPS.
   Compute no earnings surprise, return, rank or event selection.
   Keep individual filings and numeric observations on the host.
   Only counts and integrity summaries leave it.
