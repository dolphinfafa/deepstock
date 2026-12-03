<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { api } from '../api'
import MarkdownBlock from '../components/MarkdownBlock.vue'
import MetricChart from '../components/MetricChart.vue'
import StatusBadge from '../components/StatusBadge.vue'
import { useLiveStore } from '../stores/live'
import { marketLabel } from '../markets'

const route = useRoute()
const live = useLiveStore()
const strategy = ref<any>(null)
const error = ref('')
const auditReport = computed(() => strategy.value?.reports?.find((report: any) => report.report_type === 'granville_us_ledger_history_audit'))
const metrics = computed(() => strategy.value?.latest_run?.metrics || [])
const separateMarkets = computed(() => strategy.value?.annualization?.scope === 'separate_markets')
const progress = computed(() => [...(strategy.value?.progress || [])].sort((a, b) =>
  progressTime(b.occurred_at) - progressTime(a.occurred_at)))

function progressTime(value?: string) {
  if (!value) return 0
  const date = Date.parse(/[zZ]$|[+-]\d{2}:?\d{2}$/.test(value) ? value : `${value}Z`)
  return Number.isNaN(date) ? 0 : date
}
function progressDate(value?: string) {
  const date = progressTime(value)
  return date ? new Date(date).toLocaleString('en-GB', { timeZone: 'Asia/Shanghai', hour12: false }) : 'Unknown date'
}

function pct(value: number | null | undefined) {
  return value == null ? '—' : `${(value * 100).toFixed(2)}%`
}

async function load() {
  try { strategy.value = await api(`/strategies/${route.params.id}`); error.value = '' }
  catch (reason: any) { error.value = reason.message }
}

function displayMetric(metric: any) {
  if (metric.text_value) return metric.text_value
  if (metric.value === null) return '—'
  if (metric.unit === 'ratio') return `${(metric.value * 100).toFixed(2)}%`
  return Number(metric.value).toLocaleString('en-GB', { maximumFractionDigits: 3 })
}

onMounted(load)
watch(() => route.params.id, load)
watch(() => live.revision, load)
</script>

<template>
  <div class="page-wrap" v-if="strategy">
    <RouterLink class="back-link" :to="{ path: strategy.is_archived ? '/frozen-strategies' : '/', query: { market: strategy.market } }">← {{ strategy.is_archived ? 'Back to frozen strategies' : 'Back to the research library' }} · {{ marketLabel(strategy.market) }}</RouterLink>
    <header class="page-header strategy-heading">
      <span class="strategy-code large-code">{{ strategy.code }}</span>
      <div><div class="eyebrow">{{ marketLabel(strategy.market) }} · {{ strategy.asset_class }}</div><h1>{{ strategy.display_name }}</h1><p>{{ strategy.summary }}</p></div>
      <div class="heading-status"><StatusBadge :status="strategy.status" /><small>{{ strategy.execution_status }}</small></div>
    </header>
    <div class="version-line"><span>Current version</span><code>{{ strategy.current_version }}</code><span>Updated {{ strategy.updated_at?.slice(0, 10) }}</span></div>
    <section v-for="notice in strategy.evidence_notices || []" :key="notice.id" class="panel compact-panel form-error">
      <strong>{{ notice.title }}</strong><p>{{ notice.detail }}</p>
      <RouterLink :to="{ path: '/reports', query: { report: notice.report_id || `${notice.id}-report`, strategy: strategy.id } }">View corrected data audit report</RouterLink>
    </section>
    <div v-if="strategy.is_archived" class="panel compact-panel"><strong>Research frozen · {{ strategy.archived_at?.slice(0, 10) }}</strong><p>{{ strategy.archive_reason }}</p></div>
    <div v-if="strategy.latest_run?.status === 'paused_missing_data'" class="panel compact-panel"><strong>More data required · Research paused</strong><p>A qualifying backtest on real data is pending. Minute history, the trading calendar, and corporate actions must be complete before the owner explicitly resumes research.</p></div>
    <p v-if="strategy.latest_run?.data_end">Latest data through {{ strategy.latest_run.data_end }} · Evaluation date {{ strategy.latest_run.as_of_date }}</p>
    <p v-if="strategy.latest_run?.run_type?.startsWith('tail_momentum_')">{{ strategy.latest_run.summary }}</p>
    <p v-if="strategy.latest_run?.run_type === 'granville_stock_us_effective_correction'">The linked effective-date membership correction retains all 12 original US cases. See the original report for A-share results. Earlier US reports and coverage warnings remain part of the audit.</p>
    <section v-if="auditReport" class="panel compact-panel">
      <strong>Cost and exit attribution · Long-history admission checks</strong>
      <p>Diagnostic only. No new backtest. All 12 original cases and both WBA blocks remain. The report covers complete-cycle exit costs, actual base and 10 bp paths, and the 1,305-symbol coverage and window inventory.</p>
      <RouterLink :to="{ path: '/reports', query: { report: auditReport.id, strategy: strategy.id } }">View aggregate diagnostic report</RouterLink>
    </section>
    <section v-if="separateMarkets" class="detail-grid">
      <article v-for="(result, market) in strategy.market_results" :key="market" class="panel">
        <div class="section-title"><div><small>{{ marketLabel(String(market)) }} · {{ result.currency }}</small><h2>{{ result.symbol }} · Independent backtest</h2></div></div>
        <p>Fixed headline candidate:{{ result.principal_variant }}<template v-if="result.principal_exit_policy"> / {{ result.principal_exit_policy }}</template> · Base cost · Report period</p>
        <p v-if="(strategy.evidence_notices || []).some((notice: any) => notice.market === String(market))" class="form-error">These historical outputs are affected by a coverage gap and are retained for audit. They are unsuitable for full-period performance or optimization conclusions.</p>
        <p v-if="result.current_experiment_status === 'not_rerun_historical_evidence'">A-shares were not rerun. The results below retain the October 6 evidence.</p>
        <div v-if="result.metrics" class="metric-list">
          <div><span>Annualized return</span><strong>{{ pct(result.metrics.annualized_return) }}</strong></div>
          <div><span>Cumulative return</span><strong>{{ pct(result.metrics.total_return) }}</strong></div>
          <div><span>Maximum drawdown</span><strong class="loss">{{ pct(result.metrics.maximum_drawdown) }}</strong></div>
          <div><span>Sharpe</span><strong>{{ result.metrics.sharpe_ratio?.toFixed(2) ?? '—' }}</strong></div>
          <div><span>100% buy-and-hold annualized return / drawdown</span><strong>{{ pct(result.benchmark_metrics.annualized_return) }} / {{ pct(result.benchmark_metrics.maximum_drawdown) }}</strong></div>
          <div><span>Annualized benchmark at 80% initial exposure</span><strong>{{ pct(result.matched_benchmark_metrics.annualized_return) }}</strong></div>
          <div><span>Average exposure / Annualized turnover</span><strong>{{ pct(result.metrics.average_exposure) }} / {{ result.metrics.annualized_turnover.toFixed(2) }}</strong></div>
          <div><span>Fixed rolling windows with losses</span><strong>{{ result.diagnostics.negative_windows }} / {{ result.diagnostics.walk_forward_windows }}</strong></div>
        </div>
        <p v-if="result.metrics">{{ result.metrics.start }} — {{ result.metrics.end }} · {{ result.metrics.trading_days }} sessions</p>
        <p v-else class="form-error">Fixed primary candidate incomplete:{{ result.diagnostics.blocking_reason }}. The fixed candidate is retained.</p>
        <p v-if="result.principal_exit_policy">Universe:{{ result.universe_count }} historical members · Up to 5 positions.{{ result.diagnostics.walk_forward_status === 'insufficient_history_for_504_plus_252_sessions' ? 'A complete rolling validation window requires 504 + 252 sessions.' : '' }}</p>
        <small>Commission per side {{ result.cost_basis.commission_bps }} bp (minimum {{ result.cost_basis.minimum_commission }} {{ result.currency }}) + slippage {{ result.cost_basis.slippage_bps }} bp · Stress slippage {{ result.cost_basis.stress_slippage_bps }} bp. Cash interest is zero.<br />{{ result.cost_basis.price_model }}<br />The retrospective holdout is for research only. Prospective out-of-sample validation is pending.</small>
        <div class="table-wrap"><table><thead><tr><th>All fixed candidates</th><th v-if="result.principal_exit_policy">Exit rule</th><th>Costs</th><th>Annualized</th><th>Drawdown</th><th v-if="result.principal_exit_policy">Status</th></tr></thead><tbody><tr v-for="item in result.cases" :key="`${item.variant}-${item.exit_policy || ''}-${item.cost_case}`"><td>{{ item.variant }}</td><td v-if="result.principal_exit_policy">{{ item.exit_policy }}</td><td>{{ item.cost_case }}</td><td>{{ pct(item.periods.full?.annualized_return) }}</td><td>{{ pct(item.periods.full?.maximum_drawdown) }}</td><td v-if="result.principal_exit_policy" :title="item.blocking_reason">{{ item.status === 'blocked' ? item.blocking_reason : 'Complete' }}</td></tr></tbody></table></div>
        <section v-if="result.sizing_experiment">
          <h3>US equities experiment: Reduce high-volatility positions</h3>
          <p>Entry size = 16% × min(1, median 20-day volatility of eligible stocks / 20-day stock volatility). Uses the prior close. Low-volatility positions keep their original size and unused capital stays in cash. Entry, 7-day exit, ranking, costs, and the headline candidate remain fixed.</p>
          <div class="table-wrap"><table><thead><tr><th>Sizing policy</th><th>Costs</th><th>Cumulative</th><th>Annualized</th><th>Sharpe</th><th>Drawdown</th><th>Annual turnover</th><th>Average exposure / Cash</th><th>Costs / Initial capital</th></tr></thead><tbody>
            <tr v-for="item in result.sizing_experiment.cases" :key="`${item.sizing_policy}-${item.cost_case}`">
              <td>{{ item.sizing_policy === 'fixed_16pct' ? 'Original 16% baseline' : 'Reduced high-volatility sizing' }}</td><td>{{ item.cost_case }}</td><td>{{ pct(item.periods.full?.total_return) }}</td><td>{{ pct(item.periods.full?.annualized_return) }}</td><td>{{ item.periods.full?.sharpe_ratio?.toFixed(2) ?? '—' }}</td><td>{{ pct(item.periods.full?.maximum_drawdown) }}</td><td>{{ item.periods.full?.annualized_turnover?.toFixed(2) ?? '—' }}</td><td>{{ pct(item.periods.full?.average_exposure) }} / {{ pct(item.average_cash_fraction) }}</td><td>{{ item.status === 'blocked' ? item.blocking_reason : pct(item.diagnostics?.cash_identity.direct_cost_initial_capital_ratio) }}</td>
            </tr>
          </tbody></table></div>
          <small>All four cases are retained. Base and stress baselines match the old ledger SHA and reproduce daily and trade-level records. The history has already been observed and has zero full rolling windows. See the report for subperiods, costs, and sizing. Research only.</small>
        </section>
        <section v-if="result.optimization">
          <h3>Single change: one entry per signal episode</h3>
          <p>Only the repeat-entry rule changed. All comparisons remain available and the headline metrics use the original baseline. The table covers already observed history.</p>
          <div class="table-wrap"><table><thead><tr><th>Entry policy</th><th>Costs</th><th>Annualized</th><th>Drawdown</th><th>Annualized turnover</th><th>Average exposure</th><th>Repeat buys in the same episode</th><th>Costs / Initial capital</th></tr></thead><tbody>
            <tr v-for="item in result.optimization.cases" :key="`${item.entry_policy}-${item.cost_case}`">
              <td>{{ item.entry_policy === 'signal_level' ? 'Original baseline' : 'Once per episode' }}</td><td>{{ item.cost_case }}</td><td>{{ pct(item.periods.full?.annualized_return) }}</td><td>{{ pct(item.periods.full?.maximum_drawdown) }}</td><td>{{ item.periods.full?.annualized_turnover?.toFixed(2) ?? '—' }}</td><td>{{ pct(item.periods.full?.average_exposure) }}</td><td>{{ item.diagnostics?.same_episode_repeat_buys ?? '—' }}</td><td>{{ item.status === 'blocked' ? item.blocking_reason : pct(item.diagnostics?.cash_identity.direct_cost_initial_capital_ratio) }}</td>
            </tr>
          </tbody></table></div>
          <small>The cost ratio divides recorded expenses by initial capital. See the reports below for exit attribution, stress costs, and subperiod results.</small>
        </section>
      </article>
    </section>
    <section class="panel compact-panel annualized-slot"><span>Annualized return · {{ strategy.annualization?.scope || 'Not established' }}</span><strong>{{ separateMarkets ? 'Shown by market' : strategy.annualization?.value == null ? 'Unavailable' : `${(strategy.annualization.value * 100).toFixed(2)}%` }}</strong><p>{{ strategy.annualization?.short_sample ? 'Indicative short-sample annualization. Excluded from admission decisions.' : '' }} {{ strategy.annualization?.reason }} {{ strategy.annualization?.data_start || '' }} — {{ strategy.annualization?.data_end || '' }}<template v-if="strategy.annualization?.sessions"> · {{ strategy.annualization.sessions }} sessions</template></p><small>{{ strategy.annualization?.cost_basis }}</small><div v-if="strategy.latest_run?.data_versions?.length">Input versions:<RouterLink v-for="version in strategy.latest_run.data_versions" :key="version" :to="{ path: '/data', query: { version } }"><code>{{ version.slice(0, 12) }}</code> </RouterLink></div></section>
    <section class="detail-grid">
      <article class="panel thesis-panel"><div class="section-title"><div><small>THESIS</small><h2>Strategy thesis</h2></div></div><MarkdownBlock :content="strategy.thesis_md" /></article>
      <article v-if="!separateMarkets" class="panel"><div class="section-title"><div><small>LATEST EVIDENCE</small><h2>Latest metrics</h2></div></div><div class="metric-list"><div v-for="metric in metrics" :key="`${metric.scope}-${metric.name}`"><span>{{ metric.name.replaceAll('_', ' ') }}</span><strong :class="{ loss: metric.value < 0 }">{{ displayMetric(metric) }}</strong><small>{{ metric.scope }}<template v-if="metric.benchmark"> · {{ metric.benchmark }}</template></small></div></div></article>
    </section>
    <section v-if="!separateMarkets" class="panel chart-panel"><div class="section-title"><div><small>METRIC PROFILE</small><h2>Metric profile</h2></div><span>Original scales retained for quick reference</span></div><MetricChart :metrics="metrics" /></section>
    <section class="panel"><div class="section-title"><div><small>RESEARCH PROGRESS</small><h2>Research progress</h2></div></div><div class="timeline progress-timeline" tabindex="0" role="region" aria-label="Research progress, latest first"><div v-for="item in progress" :key="item.id" :class="['timeline-item', item.status]"><i /><div><div><strong>{{ item.title }}</strong><StatusBadge :status="item.status" /></div><time :datetime="item.occurred_at">{{ progressDate(item.occurred_at) }}</time><p>{{ item.detail }}</p><small>{{ item.stage }}</small></div></div><p v-if="!progress.length" class="empty-state">No research progress recorded.</p></div></section>
    <section class="panel"><div class="section-title"><div><small>RUN HISTORY</small><h2>Research runs</h2></div></div><div class="table-wrap"><table><thead><tr><th>Date</th><th>Type</th><th>Status</th><th>Summary</th><th>Metric count</th></tr></thead><tbody><tr v-for="run in strategy.runs" :key="run.id"><td>{{ run.as_of_date || '—' }}</td><td>{{ run.run_type }}</td><td><StatusBadge :status="run.status" /></td><td>{{ run.summary }}</td><td>{{ run.metrics.length }}</td></tr></tbody></table></div></section>
    <section class="detail-grid">
      <article class="panel"><div class="section-title"><div><small>REPORTS</small><h2>Research Reports</h2></div></div><RouterLink class="report-row" v-for="report in strategy.reports" :key="report.id" :to="{ path: '/reports', query: { report: report.id, strategy: strategy.id } }"><div><strong>{{ report.title }}</strong><small>{{ report.report_type }}</small></div><time>{{ report.as_of_date }}</time></RouterLink></article>
      <article class="panel"><div class="section-title"><div><small>RESEARCH NOTES</small><h2>Related notes</h2></div></div><div v-if="!strategy.notes.length" class="empty-state">No linked research notes.</div><div class="note-row" v-for="note in strategy.notes" :key="note.id"><p>{{ note.original_text }}</p><div><StatusBadge :status="note.status" /><span>{{ note.recommendation }}</span></div></div></article>
    </section>
  </div>
  <div v-else class="page-wrap"><div v-if="error" class="form-error">{{ error }}</div><div v-else class="loading-state">Loading strategy research…</div></div>
</template>
