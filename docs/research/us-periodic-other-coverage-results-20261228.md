# One recovered fiscal comparison and a separate June conflict

December 28, 2026 in China. **60 of the 61 new pairs**
have corresponding year and period tags under an explicit
legacy DEI reading. Of those, 56 have only one registrant
on both sides. The original [59 and 55](us-periodic-other-originals-results-20261228.md)
are unchanged. Six annual pairs still meet both strict
section checks.

The [review](us-periodic-other-coverage-plan-20261228.md)
reopened all 604 distinct receipts. On 482 earlier originals
both fiscal checks agree byte for byte in their derived
observations. The additional taxonomy affects exactly one
of the 122 new originals. It is the [2021 SEC DEI namespace](https://xbrl.sec.gov/dei/2021/).
The [revised reader](../../scripts/report_sec_periodic_fiscal.py)
accepts that exact namespace under an explicit option only.
Context, issuer, dates, amendment and duplicate checks remain
in force.

## Electronic Arts

Eight original filings have a March 31 year-end, issuer
contexts starting on April 1, printed report checkboxes
and period ends, and hidden quarterly or annual designations.
The 2023 annual also repeats the same fiscal year visibly
four times. The year-end association below is a separate
calendar comparison. No declared year was overwritten.

| Quarter and source | Report date | Hidden year | March fiscal year | Result |
| --- | --- | ---: | ---: | --- |
| [Q3](https://www.sec.gov/Archives/edgar/data/712515/000071251523000008/ea-20221231.htm) | 2022-12-31 | 2023 | 2023 | Recovered with DEI 2021 |
| [Q3](https://www.sec.gov/Archives/edgar/data/712515/000071251524000007/ea-20231231.htm) | 2023-12-31 | 2024 | 2024 | Matches |
| [Q1](https://www.sec.gov/Archives/edgar/data/712515/000071251523000037/ea-20230630.htm) | 2023-06-30 | 2023 | 2024 | Preserve conflict |
| [Q1](https://www.sec.gov/Archives/edgar/data/712515/000071251524000039/ea-20240630.htm) | 2024-06-30 | 2025 | 2025 | Two-step hidden year |

The [January 2023 release](https://news.ea.com/press-releases/press-releases-details/2023/Electronic-Arts-Reports-Q3-FY23-Financial-Results/default.aspx)
describes the first observation as FY23 Q3. The
[August 2023 earnings exhibit](https://www.sec.gov/Archives/edgar/data/712515/000071251523000034/earningspressrelease2023_0.htm)
labels the June 2023 period FY24 Q1. Both September
periods and the two March annuals agree with the issuer
year-end comparison. Preserve the original June observation.

## Section coverage

All 88 quarterly originals contained an Item 1A title and
a recognized risk heading. No missing section was inferred.
References to other documents overlap the classifications.
Four unchanged-wording cases contain qualifying language.

| Quarterly risk classification | Current | Prior | Both boundary links on that single document |
| --- | ---: | ---: | ---: |
| Unchanged wording | 22 | 21 | 40 |
| Short reference | 6 | 6 | 11 |
| Other short | 6 | 6 | 12 |
| Long | 10 | 11 | 0 |

Among the 21 long quarterly readings 12 disagree at the
end, six have a verified start only, two links have
imprecise targets and one has no qualified caption link.
Separately 30 of 88 meet the prior reference pattern.
Among 34 annual originals all 34 risk passages are long,
19 also have both boundary links. Assess wording and
boundaries separately from any predictive study.

Use [the offline verification](../../scripts/report_sec_periodic_other_coverage.py)
on Windows under Conda deepstock after the complete
receipt check with
`python -B -m scripts.report_sec_periodic_other_coverage --save`.
SHA-256 `646713852bfc3bce845179a4445a8e7e04aa910e2323c922210c0c349bbe60b0`.
