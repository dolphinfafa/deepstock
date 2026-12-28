# Adjacent disclosure periods for four C1 control histories

December 28, 2026 in China. Follow the [directory bounds](cn-control-next-periods-plan-20261228.md),
[title rules](cn-control-next-titles-plan-20261228.md) and
[original PDF plan](cn-control-next-files-plan-20261228.md).
The archive scan checked 16 server and 29 quantitative
records. All 18 earlier filtered anchors in scope agree
with the unrestricted public announcement lists.

| Code | First day | Last day | Pages | Dated entries |
| --- | --- | --- | ---: | ---: |
| 002357 | 2013-07-16 | 2013-12-31 | 2 | 45 |
| 002358 | 2013-07-16 | 2013-12-31 | 2 | 43 |
| 002357 | 2014-01-01 | 2014-04-30 | 2 | 40 |
| 002358 | 2014-01-01 | 2014-04-30 | 2 | 36 |
| 002564 | 2016-01-01 | 2016-04-30 | 4 | 91 |
| 002563 | 2015-03-26 | 2015-04-30 | 1 | 19 |
| Total | | | 13 | 274 |

The 13 public responses contain 194,282 uncompressed
bytes. The fixed screen kept 58 filings, comprising 11
full reports, six quarterly bodies, five summaries and
36 other documents. There are 18, 20, 8 and 12 files
respectively in ascending code order. The complete
registered dates remain available for other checks.

The quantitative archive provided eight earlier copies
and the server held file 63846731. Only 49 were missing.
Three release titles came first, totaling 1,395,229 bytes.
The 49 new files total 15,342,422 bytes. All 57 local
documents and the one server report have two complete
readings. Of 1,216 physical pages, 1,196 match after
normalization and 20 differ. No blank pages. Check
individual table cells independently, including in
otherwise matching pages. See the [balance results](cn-control-next-balances-results-20261228.md).

## Reproduce offline

From Conda deepstock, prefix each module name with
`python -B -m scripts.` on the designated host. The
commands here use local evidence only. The source
registers and the allocation precede the file checks.

```text
server        cn_control_next_inventory server --save
quantitative  cn_control_next_inventory quantitative --save
quantitative  cn_control_next_windows --first --save
quantitative  cn_control_next_windows --save
quantitative  cn_control_next_titles quantitative --save
server        cn_control_next_titles server --save
quantitative  cn_control_next_files --first --save
quantitative  cn_control_next_files --save
quantitative  cn_control_next_readings quantitative --save
server        cn_control_next_readings server --save
```

| Evidence | SHA-256 |
| --- | --- |
| Server inventory | `7d5e4a802d609caa0fc3d49a4de05d62885a19396256714bd799669ebf431de4` |
| Quantitative inventory | `7303fa68df8989b3f61ecc21c1c6df344ecd1a98ea0f1990f99176670307d8a0` |
| First window | `71e174ad97d7c30003f3295ed1661fe78166a5b35168306ed17af6d7c7d84fde` |
| All windows | `c421c8873ecbed38ae097de0fad3a79ae59bc3b0ed449f3186b7595ea6a8e604` |
| First three files | `e333cb526497923ae499679492367e142630b829b347f220e2f1b64e145cd414` |
| New documents | `d867b23a0517a4a554fb05c30aa26821f7683f9d295ad9940cd6e96c5c6f6372` |
| Server readings | `446102bbe2671bee1429a43158b4805166ab2055d47e3299a0e15e7d72fe2d4b` |
| Quantitative readings | `b8bebf6c991ab7091142a43dfb612380c509a8a5f9e8051a29007fb337e5d202` |
