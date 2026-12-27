# Check the SEC primary amendment references outside the pilot

December 28, 2026 in China, before the first primary request. The
[offline boundary review](us-live-amendments-plan-20261228.md)
produced a fixed set of **45 primary 8-K/A documents for 43 CIKs**.
Use only operating pilot accession numbers. Keep every response
separate from the collector and the historical strategy archive.
Neither existing receipt directory has these primary documents.

| Input | SHA-256 |
| --- | --- |
| Original groups | `58fb39b95bf35f7e193cf0ffb3b03258a093f4456b06a9e19e508c49b9379891` |
| Boundary audit | `57bca08a8c474a28469a6d44b7588a554cef2c7632789ee50d22eada3c832e21` |
| Ordered request set | `0378d7870a21d56dfd7b66f308832183cbd50e443d30fa966b9e22dcf499e2c7` |

1. Include all 45 filings. Dates run from December 4 through
   December 23, 2026. Require a single sequence-one primary with
   matching file name, relative link, form, CIK and accession in
   the original header. Use the quantitative computer and its
   existing SEC gate and contact. Use the [SEC fair access
   guidance](https://www.sec.gov/search-filings/edgar-search-assistance/accessing-edgar-data).
   Make one serial request per missing document, at most one per
   second outside the live collector window. No redirects, new
   credentials, subscriptions, exhibits or additional targets.
   Check the existing cooldown. Keep all retained prefixes. Halt
   on an error or incomplete page and preserve the failed attempt.
   Retain the 12 GiB reserve and the existing document-size limit.
2. Save original request identity, response, receipt time,
   evidence and body hashes in an isolated local archive. Verify
   every response by a fresh offline read. Never backdate a
   receipt, update a pilot link or supply a historical event from
   these documents. No network access without the collection flag.
3. Check explicit references to the original Form 8-K in the
   amendment, distinguishing actual filing dates, report dates,
   exhibits and unrelated filings. Report evidence on the seven
   matched and 38 other amendments separately. Preserve ambiguous
   dates and absence of evidence. Check any explicit original date
   that falls within the observed daily-index range against the
   original issuer records before considering a wider search.
   Do not infer a unique original from one matching date.
4. No historical study data, trading, returns, prices, affected
   security assignment, outcome labels, paid inference or new
   trial. Keep all individual records on the quantitative host.
   Only aggregated operational findings belong in the work log.
