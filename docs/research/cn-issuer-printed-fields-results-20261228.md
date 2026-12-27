# C1 printed fields and earlier issuer checks

December 28, 2026 in China. Of the 144 issuer-months still
open after the [earlier announcement review](cn-issuer-disclosures-evidence-20261228.md),
42 have additional contemporary identity evidence. Of those,
38 also clear the prior field tests and 26 also have a
single unmarked release. The other 102 remain open. This
does not add new signed totals, alter the 240 provider gaps
or constitute approval for an investment decision.

| Nested criterion | Earlier | Physical checks | Including earlier periods | Normal quoted, final |
| --- | ---: | ---: | ---: | ---: |
| Original numerical agreement | 641 | 641 | 641 | 515 |
| Identity supported | 497 | 519 | 539 | 426 |
| Also clear on fields | 312 | 330 | 350 | 257 |
| Also sole and unique | 177 | 195 | 203 | 154 |
| Identity still open | 144 | 122 | 102 | 89 |

## The two original vetoes

Apply the [printed field plan](cn-issuer-printed-fields-plan-20261228.md)
to all 42 unresolved documents, with both Poppler orders,
PDFium and pypdf. Retain the previous ten-page readings and
verify every original hash. Only the six competing-code and
seven competing-caption documents can qualify for a change.
Read the physical rows on the original page coordinates.
Require label, date and name agreement across independent
engines, retaining contrary evidence from any reader.

- The seven other code labels in six documents all name
  other incorporated companies on the same physical row.
  Five are in definitions in four filings. Two refer to an
  abbreviation for a named company in narrative. For
  [600666 page 3](https://static.cninfo.com.cn/finalpage/2016-08-26/1202620366.PDF#page=3)
  one reading splits the other code. The other three and
  the physical line resolve the definition. Keep the earlier
  flag. Four of the six documents have independent issuer
  labels on other pages.
- For caption differences, require the correct first-page
  title and the same header in the first 100 points of page
  two. An additional period must be below that header and
  quoted in an identifiable body context. In [600112 page 2](https://static.cninfo.com.cn/finalpage/2018-04-25/1204734037.PDF#page=2)
  the prior annual is cited in a listing risk discussion low
  on the page. The filing year is consistent on both headings.
  The other body references are on 000511, 002450 and a
  cancelled 000972 report. Never reinstate a cancelled report.
- Keep actual caption conflicts. [600391](https://static.cninfo.com.cn/finalpage/2016-04-29/1202264073.PDF#page=1)
  has the prior Q1 year on the cover and the next page.
  [000525](https://static.cninfo.com.cn/finalpage/2016-08-02/1202524457.PDF#page=2)
  has a prior half-year heading on page two. [000070](https://static.cninfo.com.cn/finalpage/2019-04-30/1206159291.PDF#page=1)
  has a prior Q1 year in the first-page heading.

Five documents clear the direct tests. They account for 22
additional months across four issuers after checking every
required path. Of these, 10 are other-code cases and 12 the
600112 body citation. One directly verified 000066 annual
still requires proof of the identity on a separate Q3 report.

## Four earlier-period checks

The four documents with a contextual interpretation and
without a direct company code affect 20 more months. Reuse
11 original server reports and 10 on the quantitative host,
and read [six earlier counterparts](cn-issuer-printed-earlier-six-20261228.md)
totalling 1,880,753 bytes. The sole incomplete quarterly
interval affects 000536, for which only the complete H1
2012 comparison contributes. We excluded every marked,
incomplete or competing group. An earlier identity needs
a complete pair, an exact code and name, consistent forms,
no contrary printed names, and a disclosure strictly before
the subject.

| Subject | Supporting earlier report periods | Added months | Normal quoted |
| --- | --- | ---: | ---: |
| 000536 Q3 2013 | H1 2012 | 5 | 5 |
| 000066 Q3 2017 | FY 2016, H1 2017 | 6 | 6 |
| 000511 Q1 2018 | Q3 2017 | 2 | 1 |
| 002450 FY 2018 | FY 2017, Q1, H1 and Q3 2018 | 7 | 0 |

The remaining cases include 51 marked only, 7 marked and
incomplete, 15 competing captions, 18 missing names, 10
missing both a name and caption and the earlier same-day
name conflict. Retain the original 247 marked, 73 tied, 15
revised amount and one disagreement flags across the full
primary amount population. Counts can overlap.

## Offline reproduction

Run in Conda deepstock. Steps one to three and five and seven
are on the server. Steps four and six are on the quantitative
computer. Transfer only the hashed cover and evidence records.

```bash
python -B -m scripts.cn_issuer_printed_fields --save
python -B -m scripts.report_cn_printed_evidence --save
python -B -m scripts.cn_printed_earlier_reports server --save
python -B -m scripts.cn_printed_earlier_reports quantitative --save
python -B -m scripts.report_cn_printed_earlier_evidence --save
python -B -m scripts.cn_printed_counterparts --save
python -B -m scripts.report_cn_printed_links --save
```

| Record | SHA-256 |
| --- | --- |
| Physical evidence | `f0eae22b6d466a3af7f3d7b9560e975d843d74eae3b8b44b82034eb3cbc5b6ff` |
| Monthly check | `10ec98a8eadb14454ca8cea4c3f3496200828909a437632385caabc01159e572` |
| Server | `b1e21281132ee1aac0f61eb428d4255965b0848e6e5830834695bf494f7f32ce` |
| Quantitative | `b28660430fc3381024363195b4fad7fc3bfab828bdf284d5e6fc3526c5c8d96a` |
| Prior analysis | `a48e5507bf99cb536fc17dd8498723b1e0b3d8e8a132c80ec9d7c3d02430a60e` |
| Six originals | `3eee0b3a8a24e34db422f611e6f750cf5b68babedd8e6a6e60624fdb164faff1` |
| Combined result | `f4c269449970a8eff753b1aff04eb2cc4d83e72cab6d45fa39558adc09f690ad` |
