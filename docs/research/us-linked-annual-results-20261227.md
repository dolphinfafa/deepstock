# Separately filed annual reports and earlier EPS amounts

December 27, 2026. Three missing pairs have EPS in a separate
annual exhibit. **All three periodic filings arrived after the
original decision bound.** The [original EPS study](us-exhibit-history-20261227.md)
and [alternate attachment counts](us-other-exhibits-20261227.md)
stand. Do not use late filings as inputs on earlier event dates.

## Complete register

Start from [the eight fixed EDGAR links](us-linked-annual-plan-20261227.md)
among 101 annual and 263 quarterly primary documents. All eight
originals were retrieved on the quantitative computer and verified
by filing, document, response and observation time. The 10-K and
its attachment must share the same accession and issuer. Require
printed year and exhibit designation. The six missing both current
terms in the primary have inline XBRL facts in Exhibit 13. The two
control attachments for CIK 820027 have an image each and no inline
facts. Their primary documents already carry both terms.

Resolve the attachment's context and unit references within its
own 10-K. Reject competing definitions. Of 66 EPS facts, four with
dimensions stay separate. Each of the other 62 has a printed cell
with the same signed USD per share value. Preserve every repeated
cell. The three readings per issuer refer to the earlier original,
the later comparative and the current year. All nine have both
concepts in the same table with unambiguous fiscal duration. Only
the three for CIK 1390777 also pass the strict printed row labels
for **both** basic and diluted. An unqualified per-share label alone
does not identify basic EPS.

| CIK | 8-K session | 2023 10-K accepted in UTC | Original 2022 diluted | Comparative 2022 diluted | 2023 diluted |
| --- | --- | --- | ---: | ---: | ---: |
| [72971](https://www.sec.gov/Archives/edgar/data/72971/000007297124000064/wfc-20231231_d2.htm) | Jan 12 | 2024-02-20 22:06:58 | 3.14 | 3.27 | 4.83 |
| [1390777](https://www.sec.gov/Archives/edgar/data/1390777/000139077724000051/bk-20231231_d2.htm) | Jan 12 | 2024-02-28 21:31:29 | 2.90 | 2.90 | 3.87 |
| [36104](https://www.sec.gov/Archives/edgar/data/36104/000003610424000018/usb-20231231_d2.htm) | Jan 17 | 2024-02-20 22:10:20 | 3.69 | 3.69 | 3.27 |

## What changed at Wells Fargo

- The [original 2022 annual exhibit](https://www.sec.gov/Archives/edgar/data/72971/000007297123000071/wfc-20221231_d2.htm)
  was accepted on February 21, 2023 at 22:13:29 UTC. It supports
  diluted EPS of USD 3.14 and a basic tag of USD 3.17.
- The [January 12, 2024 8-K supplement](https://www.sec.gov/Archives/edgar/data/72971/000007297124000004/wfc4qer01-12x24ex992xsuppl.htm)
  was accepted at 11:45:19 UTC. Two distinct annual diluted cells
  show the revised 2022 amount of USD 3.27. The associated note
  identifies retrospective application of ASU 2018-12. This is a
  separate attachment. Keep the repeated cells outside the original
  single-cell screen.
- The [2023 annual exhibit](https://www.sec.gov/Archives/edgar/data/72971/000007297124000064/wfc-20231231_d2.htm)
  explicitly reconciles the 2022 diluted amounts. The first year
  group in its adoption table is 2022 and the other group is 2021.
  The 2022 columns give USD 3.14 plus USD 0.13 equals USD 3.27.
  The revised basic tag of USD 3.30 differs from the original
  USD 3.17. Do not infer a separate basic adjustment row by
  subtraction. The reconciliation test verifies one diluted row.

These dates establish the relative order of the retained documents.
They do not establish the first public disclosure of a revision,
delivery to the collector in 2024 or its usability at a signal
time. Preserve unchanged all original decisions, development
boundaries and the holdout lock. No price or return was read.

## Offline verification

On the quantitative computer run these modules in the deepstock
Conda environment. No new download is needed.

```sh
python -B -m scripts.report_sec_annual_links --save
python -B -m scripts.capture_sec_annual_links
python -B -m scripts.report_sec_annual_terms --save
```

| Evidence | SHA-256 |
| --- | --- |
| Links | `6cdaa312a3262a3bd23f259f32dbc41dd0ba9713486af840ccccca52f97fb9a1` |
| Eight receipts | `7b96962a9f86acb5551e981b07df6253add6bd2f78185de6651c1961f6d915ce` |
| Paired readings | `08a4cac860c162146794e4925c0ca41b057e9f2abf890907640d105507002b1b` |
| Period and adjustment checks | `469e3d32887e9a9c6be55055908b47edf313d2f0f9189dad818113d537f2c88e` |
