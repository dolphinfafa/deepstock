# Fixed complete ADX prospective comparison

Compare ADX14 (confirmation5,hold10,reentry20), original ARC (3/5), and SPY.
Fixed stock Turtle55/20/5 USD25mADV, defensiveETF and grid modules;5bp per
traded-weight side,10%L1 band,10-session execution-route cooldown, existing
risk caps. Daily target-weight analytical research, not shares/fills/orders.
Granville and the A-share auction stay independent.

Windows daily Deepstock_ADX_Shadow runs at07:45China via run_scheduled_task.
Installer backs up prior same-name task XML; original07:30defensive task stays.
Capture the entire current/past S&P500 list, security lifetimes, unpadded
TOTALRETURN quotes/activity and reviewed ALLMARKETDAYS effective membership.
Seven ETFs cover every exchange session. Member gaps block; never replace
survivors or pad prices. Historical module/control warmup starts2024; only
persisted prospective plans earn next-day returns. Licensed data, positions
and SQLite remain Windows-local; only bounded aggregate reports cross nodes.

Plans must finish before the following XNYS open. Serialize runs; commit plan
and settlement together, charge initial entry and recover retry reports from
SQLite. Missing daily plans end a segment without fabricated returns; an
unresolved held quote cannot disappear through reset. Save prospective
route-age, rebalance and account-risk state. Late runs never backdate plans.
Missing inputs produce input_blocked; missing held prices produce
settlement_blocked. A late plan produces missed_decision_cutoff with no
invented input failures or prospective plan.

Authenticated POST /api/agent/research/adx-shadow enforces fixed policy,
count/review gates, finite metrics, immutable successful same-date evidence
and idempotent retry. Dates/segments cannot move backwards. Reports/progress
augment ARC without replacing old headline metrics.126settled sessions and4
ADXstate switches permit human review only, never automatic promotion.

## December 25 continuity review

The [offline continuity review](../../docs/research/adx-continuity-20261225.md)
matched 21 plans and 15 settlements across six separate segments through
December 24. Only the current segment counts toward review. It starts
with two plans, one settlement and zero ADX switches at this checkpoint.
Do not fill the 31 missing sessions or use an exit code as evidence of
a successful plan. Check the actual result, completed US date, input
identity and deployment acknowledgement together. The
[shared interruption check](../../scripts/report_observation_overlap.py)
found 32 duplicate attempts on 23 missing closes. None may replace
a missing plan. Keep the original tasks and assess each independently.

## Capture metadata delivery, December 25

Keep the original 07:45 China task, ledger, cutoff and aggregate endpoint.
The 07:30 Defensive inventory can take its snapshot before this capture.
After saving and publishing a successful observation, the existing ADX
command now verifies the saved plan, capture digest, ordered upstream IDs
and combined export. It publishes only metadata for those exact versions
through the existing data catalog. No prices, positions, capture records,
file paths or account data cross nodes. Failed or late plans produce only
the existing observation report.

To retry a failed catalog publication for the latest recorded plan, run
`conda run -n deepstock python -m scripts.run_adx_shadow --catalog-only`
on the quantitative computer. The retry reads the plan database in
read-only mode. It cannot call the SDK, recompute targets, settle a
second time or publish a second observation. The separate
`--publish-only` option continues to send the saved observation alone.
The full inventory remains available to recover older missing metadata.
Use the task exit code and both publication receipts when checking a
run. An observation can have reached the server before its catalog
publication fails.

## First new capture after the publication change

On December 29 China time the [December 28 US close](../../milestone/2026-12-29.md#catalog-delivery)
added one plan and settled the previous trading session's plan in segment
six. All 2,716 ordered input and export acknowledgements matched while
the Defensive inventory was running. The two settlements and zero
switches in this segment remain below the review thresholds. Preserve
the original five breaks. No metadata retry was needed.

## October 22 background recovery

The installation uses the shared
`python -m scripts.install_observation_tasks` installer (or --task
Deepstock_ADX_Shadow). A real temporary S4U probe must pass before replacing any
existing task. Preserve07:45China and its original action; keep backups and
restore on registration failure. SDK/files/network incompatibility leaves the
interactive configuration intact. No password/SYSTEM fallback, replayed daily
plans or order authorization. See defensive-etf-observation.md for diagnostics.

October22 actual S4U verification passed after desktop NDU startup. The original
07:45task then completed in session0 at15:24:53China,October21data,zero input
failures,segment2,zero settled sessions. It preserves two actual plans, not
invented missed-day returns. Saved-day retry changes neither plan/settlement
ledger hashes nor capture count; server summary/normal receipt agree. NDU must
remain running; the next daily trigger and logout/reboot survival remain pending.
