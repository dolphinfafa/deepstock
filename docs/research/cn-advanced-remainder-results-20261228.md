# C1 evidence for incomplete new-period additions

December 28, 2026 in China. Under the [fixed scope](cn-advanced-remainder-plan-20261228.md)
all required stamped amounts agree for **96 of 103** months if
identity and field objections are kept separate. Six have two
different signed versions on one day. One lacks a corresponding
full report. None moves to a stronger admission category.

## Earlier methods

| Earlier review on 351 advances | Clear | Other exact | Incomplete |
| --- | ---: | ---: | ---: |
| Original | 165 | 80 | 106 |
| Strict | 179 | 69 | 103 |
| Supplemental | 179 | 86 | 86 |

Keep the [strict result](cn-development-evidence-results-20261228.md).
The 103 months cover 24 issuers. There are 93 three-term totals
and ten annuals. Of 85 documents at stamped dates, reopen all 42
with questions on their original hosts. Recheck all 3,421 pages with both native readers and repeat
the cover identity and period checks. There
are 19 currently unmarked, 22 cancelled and one revised title.
Nine have direct identity, one has earlier evidence, 20 have
a name alone, three have period uncertainty, four have name
uncertainty and five have conflicting identification evidence.

| Earlier finding | Term uses | Numerical comparison |
| --- | ---: | --- |
| Original agreement | 153 | All agree |
| Identity issue | 88 | All agree, retain issue |
| No common column | 30 | All agree using eight additional readings |
| Quarterly sum warning | 11 | Annual cells agree, sum objection retained |
| More than one version | 6 | Different figures within the day |
| Missing publication | 1 | Earlier and later reports only |

The eight readings include four at 600711, one each at 600060
and 600717, [000511](cn-component-native-results-20261227.md)
on pages 6 and 111, and [000498](https://static.cninfo.com.cn/finalpage/2016-10-26/1202785752.PDF#page=25).
For 000498 both native readers repeat the heading on page 24,
two and four times respectively. Require just one current and
comparative header, agreement between the cumulative summary
on page 3 and the parent allocation on page 25, and a balanced
split of net income in both columns. Do not apply this exception
to another file.

The stamped total is 282 agreements out of 289 uses, leaving
the six conflicting and one absent. First releases give 283
agreements and 97 complete months. Last visible releases give
282 agreements and 96 complete months. Forty of the 96 stamped
matches use only sole unmarked reports and 56 have publication
warnings. Neither amount agreement nor a sole title resolves
the original identity and field objections.

## Two material publication cases

1. **002181 Q3 2016.** The original periodic records contain two
   full and two short versions. The [unfiltered check](cn-002181-versions-plan-20261228.md)
   adds a [correction notice](https://static.cninfo.com.cn/finalpage/2016-10-27/1202794026.PDF).
   The five October 27 entries all carry midnight timestamps.
   The [original](https://static.cninfo.com.cn/finalpage/2016-10-27/1202791822.PDF)
   and [revised](https://static.cninfo.com.cn/finalpage/2016-10-27/1202794028.PDF)
   full statements each agree with their own shorter version.
   The notice reallocates the same amount from minority to
   parent for both quarter and cumulative income. Consolidated
   totals and prior-year comparatives remain unchanged. The
   quarter minority amount changes sign. Both parent amounts
   increase without a sign change. Only the revised cumulative
   amount agrees in the six months from October 2016 through
   March 2017. Keep the tie and do not infer dissemination order.
2. **002450 in July 2020.** The prior-year Q1 role is stamped
   July 18, 2019. The [notice](cn-advanced-notices-results-20261227.md)
   corrects expense details without a new parent amount. An
   April 30 original and June 2020 versions cannot supply the
   missing stamped report. Separately the current Q1 2020
   role agrees at April 28 and differs at the last visible
   publication on July 22. Keep both comparisons.

## Reproduction

The one-time quantitative collection used the existing directory
and two full reports plus three absent files totaling 754,048
bytes, from 18:46:04 through 18:46:07 UTC on December 27. Retain
the acquisition times separately from the 2016 issuer day.
In Conda deepstock use the [readers](../../scripts/report_cn_advance_remainder.py)
on their respective hosts. Verify the [directory](../../scripts/capture_cn_tied_quarter.py)
and [issuer notice](../../scripts/report_cn_tied_correction.py)
locally. After the verified evidence digests reach the server,
reconcile [every term](../../scripts/report_cn_advance_positions.py).
All commands below are offline.

```bash
# Server
python -B -m scripts.capture_cn_tied_quarter server
python -B -m scripts.report_cn_advance_remainder server --save
# Quantitative host
python -B -m scripts.capture_cn_tied_quarter quantitative --save
python -B -m scripts.report_cn_tied_correction --save
python -B -m scripts.report_cn_advance_remainder quantitative --save
# Server
python -B -m scripts.report_cn_advance_positions --save
```

| Reading | SHA-256 |
| --- | --- |
| Server originals | `3185fa392a123000e8b6273d28ba7b0eff3e87630f5277ee30c9de046c9a08ab` |
| Quantitative originals | `24ea61fdf52174cbe5dca74fc08a415c2995ea636524a174ca32ec9bf5bfc71a` |
| Five publications | `840a9342a05004e7492485258e3900fa06062eb73bac36229295c6f154d6aea3` |
| Reconciled positions | `879d96c275204e09eeedcc075d1dab14a3b51067af676302d7f3758e3b364883` |
