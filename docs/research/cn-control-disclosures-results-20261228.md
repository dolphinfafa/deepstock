# Source coverage for the additional 002564 control

December 28, 2026 in China. The [fixed directory plan](cn-control-disclosures-plan-20261228.md)
verified an existing filtered server request with
16 entries including eight dated 2015 anchors. No
earlier unfiltered overlap appeared on either host
in the reviewed request archives. All eight anchors
match the full quantitative-host search exactly.

| Year | Pages | Entries |
| --- | ---: | ---: |
| 2015 | 6 | 153 |
| 2014 | 6 | 178 |
| 2013 | 4 | 103 |
| Total | 16 | 434 |

The complete public directory is 308,581 bytes before
compression. It contains 431 dated entries and three
metadata references to scripts. The latter were never
requested as documents. The [fixed screen](cn-control-title-plan-20261228.md)
retains 101. The first 80 include 12 full reports,
six summaries and six quarterly bodies. Additional
search terms contributed 21 titles. Across the final
selection ten match trading terms, six holdings, three
officer language and three lock terms. Categories overlap.
Keep all 330 other dated paths in the original directory.

## Original PDF receipts

Three documents were already available on the quantitative
computer. No additional copy was on the server. The
[bounded collection](cn-control-public-files-plan-20261228.md)
added 98 public documents totaling 46,054,275 bytes.
The first six release notices account for 1,218,395
of those bytes. Both readers returned 85 pages across
those notices, 83 identical after normalization.

| All selected files | Pages | Same nonblank text | Blank in one or both | Different nonblank text |
| ---: | ---: | ---: | ---: | ---: |
| 101 | 2,380 | 2,314 | 8 | 58 |

Forty files have a common total-share search hit and
33 an unrestricted-share hit. A lead does not decide
the column or prove the unit. Check the physical rules,
printed dates, exact opening and closing labels, reader
agreement, arithmetic and earlier share changes on
the source computer. Keep each report at its actual
date. The directory screen cannot establish public absence.

## Offline checks

Run in the Conda deepstock environment on the indicated
host. None of these CLI calls enables downloads. Keep
both original inventories, both public search receipts,
the original assignment and the three pre-existing
documents. Retain the open C1 decisions.

```bash
# Original server
python -B -m scripts.cn_control_disclosure_inventory server --save

# Quantitative computer
python -B -m scripts.cn_control_disclosure_inventory quantitative --save
python -B -m scripts.cn_control_disclosure_windows --first --save
python -B -m scripts.cn_control_disclosure_windows --save
python -B -m scripts.cn_control_disclosure_titles quantitative --save

# Original server
python -B -m scripts.cn_control_disclosure_titles server --save

# Quantitative computer
python -B -m scripts.cn_control_disclosure_files --first --save
python -B -m scripts.cn_control_disclosure_files --save
python -B -m scripts.cn_control_disclosure_readings --first --save
python -B -m scripts.cn_control_disclosure_readings --save
```

| Evidence | SHA-256 |
| --- | --- |
| [Full directory](../../scripts/cn_control_disclosure_windows.py) | `a36df6049ff2c5afee5245207d0a44ce1752d4416c729d8da4e0475610f3f5cd` |
| [Selected titles](../../scripts/cn_control_disclosure_titles.py) | `24963450ff0b8564fe350c1e597d302dce91ee02e410f1820024a3b8f731e3c0` |
| [New PDF receipts](../../scripts/cn_control_disclosure_files.py) | `a0194a2884aa365989dea97bfd336d0f08e1509832dd410ef9119afac404c750` |
| [All readings](../../scripts/cn_control_disclosure_readings.py) | `c9246c70dcebb9e47fc5f3c0dd04b54054d8e509d89b4b4bb55255dc25afa7ba` |
