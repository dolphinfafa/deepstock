# Periodic filing-day bounds in the original 200 results events

December 27, 2026. The [first cutoff comparison](us-cutoff-results-20261227.md)
screens the printed filing day and the accepted instant plus 30 minutes.
It reports long intervals after an evening acceptance when the filing
day is the following business day. The [SEC filing guidance](https://www.sec.gov/submit-filings/filer-support-resources/how-do-i-guides/determine-status-my-filing)
identifies 06:00 Eastern on the next business day for most submissions
whose transmission starts after 17:30 Eastern. Ordinary 10-Q and 10-K
reports are outside its enumerated exceptions. The
[EDGAR data guide](https://www.sec.gov/search-filings/edgar-search-assistance/accessing-edgar-data)
distinguishes dissemination from the nightly index.

- Compare reported dates and local acceptance for all 183 periodic
  documents. Keep all unmatched and untimed rows. Verify EDGAR dates,
  distinguish same-day and later dates, count exceptions, and preserve
  exact timestamps. The transmission start is unavailable. A late
  acceptance alone cannot move a report to a different date.
- Preserve the earlier 8-K and public minute bounds and the original
  09:00 decision. Compare the original periodic screen to the later
  of the 06:00 filing-day bound and acceptance plus 30 minutes.
  Do not add a second delay or impute an actual receipt. Test strict
  equality and reject filing dates before acceptance or on a closure.
  Count changes in the 40, 38 and four audited subsets, including
  simultaneous latest bounds. Verify the earlier record hashes first.
- Keep this diagnostic off the production event clock. Do not modify
  A4, any trial, results session, official acceptance, calendar,
  source, schedule or holdout. Use only existing public records and
  private evidence on the quantitative host.
