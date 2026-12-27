# What proves C1 delivery by the historical close

December 28, 2026 in China. The [frozen C1 policy](../../config/cn_monthly_c1_v1.json)
defines 15:00 Asia/Shanghai on the prior month-end. The
[Tushare daily bars](https://tushare.pro/document/2?doc_id=27)
describe a current 15:00 to 16:00 update interval and the
[daily indicators](https://tushare.pro/document/2?doc_id=32)
a 15:00 to 17:00 interval. Neither provides an individual
historical delivery timestamp. This is a separate concern
even if the market observation date and value are correct.

Review the original archive offline in Conda deepstock.
For all 108 development cutoffs verify all five exact
single-session responses, pinned request identities,
observations, immutable versions, hashes and recorded
retrieval times. Compare every archive time to the frozen
local boundary and the following session at 09:30. Keep
late acquisition distinct from late original publication.
Inspect the exact requested fields for earlier evidence.
No performance comparison, next price, assumption of
tradability, change in cutoff, additional source, holdout,
or retroactive repair. Keep economic observation time,
provider publication and local evidence time distinct.
