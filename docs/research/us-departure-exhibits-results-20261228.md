# Original exhibit and security disclosures on 117 SEC filings

December 28, 2026 in China. Of 117 retained 2024 H2 records,
64 link to a same-accession document labelled Exhibit 99.
In 56 the exhibit label or row also mentions a press, news
or media release. The document could address a different
subject. There are **108 filings** with unambiguous ticker
evidence under the conservative cover check.

## Filing structure

Follow the [inventory plan](us-departure-exhibits-plan-20261228.md).
Validate all 117 SEC HTML versions, capture times, normalized
5.02 sections and retained filing identities against the
[original disclosures](us-departure-source-results-20261228.md).
Of 117 originals, 77 list Item 9.01. There are 193 visible
same-directory references on 75 originals, to 108 distinct
documents. Keep those 75 and the 77 separate. Only a valid
same-accession SEC text filename and a visible link count.
Never generate a possible filename. There were no extra
unlinked table rows with a 99 label among the primaries with
no qualifying links, under this specific row test.

| Linked file description | Distinct documents |
| --- | ---: |
| Exhibit 99 with release wording | 59 |
| Other labelled 99 | 8 |
| Contract terms in a different exhibit label or row | 31 |
| Other qualified links | 10 |

The 67 labelled links have 63 references to 99.1, three to
99.2 and one without a subnumber. Count a file once regardless
of repeated links. All eight filings with Item 2.02 also have
a labelled 99. A release marker or contract word alone does
not determine whether the exhibit is relevant.

## Historical trading symbols

Parse visible inline facts on the original primary using the
issuer's CIK, common security title, symbol and exchange in
the same XBRL context and table row. Reject mixed contexts,
a hidden or separated field, an ambiguous issuer and a missing
or malformed value. Preserve other security classes. A visible
receipt, a title or an abbreviation alone is insufficient.
Do not fill the one shared filing from a different registrant.

The 259 trading-symbol fields occupy 256 contexts. Of these
116 have plausible common security rows, 131 are other titles,
two have mixed fields, one has a symbol limitation, five have
a hidden field and one spans separate rows. Apply the filing
checks as well, excluding other ambiguities. Of 117 filings,
105 have one usable code, three have two and nine have none.
The 111 code uses represent 88 different symbols. Of the 64
filings with a 99 link, 61 have a symbol under this test.

Transfer only public keys and symbols with the source digest.
The [next check](us-departure-channel-scope-20261228.md) is
a separate preflight. There is no release verification, new
classification, delivery finding or trial in this inventory.

## Reproduction

Run the [reader](../../scripts/report_us_h2_exhibit_inventory.py)
in Conda deepstock offline on the quantitative computer.

```bash
python -B -m scripts.report_us_h2_exhibit_inventory --save
```

| Evidence | SHA-256 |
| --- | --- |
| Native | `c28c3f22b71e3f87be9c238dde02bf987529afcb265ccb066a249bb4fd3f5748` |
| Public keys and symbols | `58c42268c76d2c0be9bd5e2b45ffc3a366d089ef5912f59c39cd9a323df183ab` |

## Operational replay correction

A separate [operating lookback](us-live-lookback-results-20261228.md)
command checked the archive digest with the embedded event
serializer, omitting the final newline. The previous archive
and fresh calculation were identical field by field. Verify
with the archive writer's own digest before saving. Preserve
both the earlier evidence and digest. This correction has no
effect on the operating collector, links or any study result.
