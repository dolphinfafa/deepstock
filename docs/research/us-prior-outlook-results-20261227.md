# Do the preceding releases contain a usable quarterly outlook?

December 27, 2026. In this [fixed set of eight](us-timely-reconciliation-results-20261227.md),
three earlier company announcements state a revenue range
for the target quarter. **Intel alone gives a GAAP diluted
EPS point for that quarter**, conditional on the midpoint
of the revenue range. Two give a non-GAAP per-share forecast.
These are the issuers' own prior disclosures. They establish
neither analyst consensus nor the latest forecast outstanding
at the event. All eight local exhibit captures occurred later.

## Quarter and accounting basis

Use the [linked observations](us-prior-outlook-20261227.csv)
and the [frozen selection](us-prior-outlook-plan-20261227.md).
Revenue in the next-quarter column is in millions of USD.
All per-share values are USD on the reporting basis printed
in the earlier filing. A dash or empty CSV cell means no
qualifying target captured in that release. There is no
comparison to actual earnings or any subsequent stock price.

| Earlier release | Target quarter ending | Revenue | GAAP diluted EPS | Non-GAAP EPS | Qualification |
| --- | --- | ---: | ---: | ---: | --- |
| [Intel, Jan 25](https://www.sec.gov/Archives/edgar/data/50863/000005086324000008/q423_earningsrelease.htm) | Mar 30, 2024 | 12,200 to 13,200 | -0.25 | 0.13 | Both EPS amounts depend on the revenue midpoint. Preserve the loss sign. |
| [Allegion, Feb 20](https://www.sec.gov/Archives/edgar/data/1579241/000157924124000004/exhibit991-pressreleasedat.htm) | Mar 31, 2024 | - | - | - | FY2024 reported EPS 6.45 to 6.60 and adjusted EPS 7.00 to 7.15. |
| [Verisk, May 1](https://www.sec.gov/Archives/edgar/data/1442145/000143774924014063/ex_631742.htm) | Jun 30, 2024 | - | - | - | FY2024 revenue 2,840 to 2,900 and diluted adjusted EPS 6.30 to 6.60. |
| [CBRE, May 3](https://www.sec.gov/Archives/edgar/data/1138118/000113811824000011/cbre-20240503x8kexx991.htm) | Jun 30, 2024 | - | - | - | Full-year 2024 core EPS 4.25 to 4.65. |
| [Jacobs, May 7](https://www.sec.gov/Archives/edgar/data/52988/000005298824000030/jfy2024q2earningsrelease.htm) | Jun 28, 2024 | - | - | - | Fiscal 2024 adjusted EPS 7.80 to 8.10. Separate repeat case. |
| [Arista, May 7](https://www.sec.gov/Archives/edgar/data/1596532/000159653224000171/ex991q124-earningsrelease.htm) | Jun 30, 2024 | 1,620 to 1,650 | - | - | The other quarterly targets are adjusted margins. |
| [CrowdStrike, Aug 28](https://www.sec.gov/Archives/edgar/data/1535527/000153552724000017/crwd-20240828xex991.htm) | Oct 31, 2024 | 979.2 to 984.7 | - | 0.80 to 0.81 | Fiscal Q3 2025. Use the quarterly column only, apart from FY2025. |
| [Apple, Aug 1](https://www.sec.gov/Archives/edgar/data/320193/000032019324000080/a8-kex991q3202406292024.htm) | Sep 28, 2024 | - | - | - | The Q3 release supplies historical figures. No direct target for Q4 identified here. |

The Intel GAAP and adjusted per-share figures have opposite
signs in the same forecast. Treating an unspecified EPS figure
as interchangeable would change the interpretation even
without looking at results. Arista gives no per-share figure
in its quarterly outlook. CrowdStrike gives two separate
periods with different revenue and adjusted EPS ranges. No
annual amount was divided into quarters. A missing forecast
here is silent about comments on a call or another public page.

## Evidence and timing

- The review replayed all 200 accessions for 174 reporting
  companies, including all seven single-display intersections
  and Jacobs. The window contained one earlier Item 2.02 per
  issuer, with 65 to 91 calendar days between filing dates.
  The only other amendment in the windows was the [Jacobs
  personnel amendment](https://www.sec.gov/Archives/edgar/data/52988/000119312524136155/d787123d8ka.htm).
  Its item tags were 5.02 and 9.01. It was not used as earnings
  evidence. No prior-only item shared an event filing day.
- The earlier filing day and SEC acceptance with the existing
  processing allowance preceded both the current acceptance and
  the start of the published minute. The eight primary filings
  contained 23 visible nonfragment links to eight distinct
  destinations. Each primary linked to just one destination.
  No other exhibit was selected. Only the existing public
  SEC client was used for the eight earlier filings and their
  eight releases. No additional Massive request, paid inference,
  product trial or account change.
- The original and next periodic end dates and forms agree with
  each fiscal transition. There were no intervening periodic
  dates or competing amendments for these pairs in the retained
  metadata. This cross-check uses filing identities and dates
  only. The target-period results were not read as forecasts.
- Each earlier release was retrieved on December 27, 2026
  between 12:14:20 and 12:14:32 UTC. These receipts cannot
  establish historical access. The checks reproduce reviewed
  source locations and accounting classifications in these
  exact versions. They are not an accuracy estimate for a
  general-purpose extractor. Preserve the original 32 guidance
  readings, both failed trials, A4 and the sealed sample.

## Offline replay on the quantitative computer

Use Conda deepstock. The following modules default to local
copies. Run in order with `python -B -m scripts.MODULE --save`.
The original, exhibit and outlook records are under the
separate prior-outlook research folder. Do not request new
copies for a replay.

| Module | Evidence SHA-256 |
| --- | --- |
| report_sec_prior_outlook_calendar | `e8efd79a9f5b5f91c4a764f233141d1841c520e03a68a614f96f35cfb4e3b77d` |
| capture_sec_prior_outlook | `1bfd7acd907784bb162e76d6301472929d34b2c30f226f8cfdc19a1762c0aed1` |
| capture_sec_prior_releases | `e0cd0c0afa4201405666352d55585f8fe23d995c3621fed323417aace9c12b0e` |
| report_sec_prior_outlook | `4aadaaa449c138ea2bae65a72429543ccbb923874bab12671f76a2b91c58bdfe` |
