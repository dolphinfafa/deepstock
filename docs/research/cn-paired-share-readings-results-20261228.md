# Paired share reading coverage

December 28, 2026 in China. The [original 449 files](cn-paired-share-inventory-20261228.md)
are retained on their collection hosts. Both native readers
finished every document with equal page counts and no
recorded exceptions. **15,603 of 16,605** pages have
nonempty text that agrees after Unicode normalization and
removal of spacing. Agreement on a page does not locate
a particular share class.

## Keep missing and different readings

Follow the [fixed two-reader plan](cn-paired-share-readings-plan-20261228.md).
The initial quantitative set of 20 is a subset of the 445
on that computer. Do not add the two rows. A blank page
means one or both native text layers are empty. Differences
below refer only to pairs where both are nonempty.

| Location | Files | Pages | Equal | Blank | Different |
| --- | ---: | ---: | ---: | ---: | ---: |
| Server | 4 | 270 | 258 | 0 | 12 |
| Quantitative, initial | 20 | 1,740 | 1,643 | 25 | 72 |
| Quantitative, all | 445 | 16,335 | 15,345 | 384 | 606 |
| Unique inputs | 449 | 16,605 | 15,603 | 384 | 618 |

At a shared page location both readers find the unrestricted
vocabulary in 158 documents, restricted vocabulary in 177,
domestic ordinary language in 152, external or B-share
language in 71 and total wording in 235. These overlapping
search hints include holder lists and references to other
entities. A bare restricted substring inside an unrestricted
label is insufficient. The initial spot check caught this
ambiguity and the [page index](../../scripts/cn_paired_share_readings.py)
uses separate negative-prefix checks before verification.

## Reproduce from the source bytes

Use the deepstock Conda environment and the verified reader
modules on each collection host. PDFium 5.16.1 and pypdf
7.4.2 are fixed. The first command runs on the archive
server and the remaining commands on the quantitative
computer. The optional refresh must agree with the original
cached readings. No API or trading connection.

```bash
python -B -m scripts.cn_paired_share_readings server --save
python -B -m scripts.cn_paired_share_readings initial --save
python -B -m scripts.cn_paired_share_readings quantitative --save
```

| Reading index | SHA-256 |
| --- | --- |
| Server | `865e1572f2ba378e821e7a598f081921265b019a2e9b0d61c0b6e15bd1d380f2` |
| First 20 | `c1c82d82b4f7143b6b54c8635815c4f2fb85a224f3cb27f9866965c915abc7c1` |
| All quantitative files | `594268d0b42375ee01152f53aeaaa5548f4df3e0a3b09dc5f0ba85d7465c2255` |

Use the [page locations](cn-paired-share-pages-results-20261228.md)
to review table candidates. The [cash allocation review](cn-paired-distribution-results-20261228.md)
checks separate wording in the two outstanding rate cases.
No admission or monthly value changes. No cost estimate,
orders, sealed strategy evaluation, new purchase or trial.
