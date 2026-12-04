<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { api } from '../api'
import MarkdownBlock from '../components/MarkdownBlock.vue'
import MetricChart from '../components/MetricChart.vue'
import StatusBadge from '../components/StatusBadge.vue'
import { useLiveStore } from '../stores/live'
import { useDisplay } from '../i18n'

const { t, label, date, number, percent: pct, formatDate, errorText } = useDisplay()

const route = useRoute()
const live = useLiveStore()
const strategy = ref<any>(null)
const error = ref<unknown>(null)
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
  const time = progressTime(value)
  return time ? formatDate(new Date(time), 'Asia/Shanghai') : t('copy.unknownDate')
}

async function load() {
  try { strategy.value = await api(`/strategies/${route.params.id}`); error.value = null }
  catch (reason) { error.value = reason }
}

function displayMetric(metric: any) {
  if (metric.text_value) return metric.text_value
  if (metric.value === null) return '—'
  if (metric.unit === 'ratio') return pct(metric.value)
  return number(metric.value, { maximumFractionDigits: 3 })
}

onMounted(load)
watch(() => route.params.id, load)
watch(() => live.revision, load)
</script>

<template>
  <div class="page-wrap" v-if="strategy">
    <RouterLink class="back-link" :to="{ path: strategy.is_archived ? '/frozen-strategies' : '/', query: { market: strategy.market } }">← {{ t(strategy.is_archived ? 'copy.backFrozen' : 'copy.backResearch') }} · {{ label('market', strategy.market) }}</RouterLink>
    <header class="page-header strategy-heading">
      <span class="strategy-code large-code">{{ strategy.code }}</span>
      <div><div class="eyebrow">{{ label('market', strategy.market) }} · {{ label('asset', strategy.asset_class) }}</div><h1>{{ strategy.display_name }}</h1><p>{{ strategy.summary }}</p></div>
      <div class="heading-status"><StatusBadge :status="strategy.status" /><small>{{ label('status', strategy.execution_status) }}</small></div>
    </header>
    <div class="version-line"><span>{{ t('copy.currentVersion') }}</span><code>{{ strategy.current_version }}</code><span>{{ t('copy.updatedOn', { date: date(strategy.updated_at) }) }}</span></div>
    <section v-for="notice in strategy.evidence_notices || []" :key="notice.id" class="panel compact-panel form-error">
      <strong>{{ notice.title }}</strong><p>{{ notice.detail }}</p>
      <RouterLink :to="{ path: '/reports', query: { report: notice.report_id || `${notice.id}-report`, strategy: strategy.id } }">{{ t('copy.correctedAudit') }}</RouterLink>
    </section>
    <div v-if="strategy.is_archived" class="panel compact-panel"><strong>{{ t('copy.frozenOn', { date: date(strategy.archived_at) }) }}</strong><p>{{ strategy.archive_reason }}</p></div>
    <div v-if="strategy.latest_run?.status === 'paused_missing_data'" class="panel compact-panel"><strong>{{ t('copy.pausedForData') }}</strong><p>{{ t('copy.pausedForDataDescription') }}</p></div>
    <p v-if="strategy.latest_run?.data_end">{{ t('copy.dataEvaluation', { end: date(strategy.latest_run.data_end), evaluation: date(strategy.latest_run.as_of_date) }) }}</p>
    <p v-if="strategy.latest_run?.run_type?.startsWith('tail_momentum_')">{{ strategy.latest_run.summary }}</p>
    <p v-if="strategy.latest_run?.run_type === 'granville_stock_us_effective_correction'">{{ t('copy.membershipCorrection') }}</p>
    <section v-if="auditReport" class="panel compact-panel">
      <strong>{{ t('copy.costExitAudit') }}</strong>
      <p>{{ t('copy.costExitExplanation') }}</p>
      <RouterLink :to="{ path: '/reports', query: { report: auditReport.id, strategy: strategy.id } }">{{ t('copy.aggregateDiagnostic') }}</RouterLink>
    </section>
    <section v-if="separateMarkets" class="detail-grid">
      <article v-for="(result, market) in strategy.market_results" :key="market" class="panel">
        <div class="section-title"><div><small>{{ label('market', String(market)) }} · {{ result.currency }}</small><h2>{{ t('copy.independentBacktest', { symbol: result.symbol }) }}</h2></div></div>
        <p>{{ t('copy.fixedHeadline') }} {{ result.principal_variant }}<template v-if="result.principal_exit_policy"> / {{ result.principal_exit_policy }}</template> · {{ t('copy.baseReportPeriod') }}</p>
        <p v-if="(strategy.evidence_notices || []).some((notice: any) => notice.market === String(market))" class="form-error">{{ t('copy.coverageGap') }}</p>
        <p v-if="result.current_experiment_status === 'not_rerun_historical_evidence'">{{ t('copy.priorCnEvidence') }}</p>
        <div v-if="result.metrics" class="metric-list">
          <div><span>{{ t('copy.annualizedReturn') }}</span><strong>{{ pct(result.metrics.annualized_return) }}</strong></div>
          <div><span>{{ t('copy.cumReturn') }}</span><strong>{{ pct(result.metrics.total_return) }}</strong></div>
          <div><span>{{ t('copy.maxDrawdown') }}</span><strong class="loss">{{ pct(result.metrics.maximum_drawdown) }}</strong></div>
          <div><span>{{ t('copy.sharpe') }}</span><strong>{{ number(result.metrics.sharpe_ratio, { minimumFractionDigits: 2, maximumFractionDigits: 2 }) }}</strong></div>
          <div><span>{{ t('copy.buyHoldComparison') }}</span><strong>{{ pct(result.benchmark_metrics.annualized_return) }} / {{ pct(result.benchmark_metrics.maximum_drawdown) }}</strong></div>
          <div><span>{{ t('copy.benchmark80') }}</span><strong>{{ pct(result.matched_benchmark_metrics.annualized_return) }}</strong></div>
          <div><span>{{ t('copy.exposureTurnover') }}</span><strong>{{ pct(result.metrics.average_exposure) }} / {{ number(result.metrics.annualized_turnover, { minimumFractionDigits: 2, maximumFractionDigits: 2 }) }}</strong></div>
          <div><span>{{ t('copy.lossWindows') }}</span><strong>{{ result.diagnostics.negative_windows }} / {{ result.diagnostics.walk_forward_windows }}</strong></div>
        </div>
        <p v-if="result.metrics">{{ date(result.metrics.start) }} — {{ date(result.metrics.end) }} · {{ t('copy.sessions', { count: number(result.metrics.trading_days) }) }}</p>
        <p v-else class="form-error">{{ t('copy.incompletePrimary', { reason: result.diagnostics.blocking_reason }) }}</p>
        <p v-if="result.principal_exit_policy">{{ t('copy.historicalUniverse', { count: number(result.universe_count) }) }} {{ result.diagnostics.walk_forward_status === 'insufficient_history_for_504_plus_252_sessions' ? t('copy.fullRollingWindow') : '' }}</p>
        <small>{{ t('copy.commission', { commission: number(result.cost_basis.commission_bps), minimum: number(result.cost_basis.minimum_commission), currency: result.currency, slippage: number(result.cost_basis.slippage_bps), stress: number(result.cost_basis.stress_slippage_bps) }) }}<br />{{ result.cost_basis.price_model }}<br />{{ t('copy.holdoutWarning') }}</small>
        <div class="table-wrap"><table><thead><tr><th>{{ t('copy.fixedCandidates') }}</th><th v-if="result.principal_exit_policy">{{ t('copy.exitRule') }}</th><th>{{ t('copy.costs') }}</th><th>{{ t('copy.annualized') }}</th><th>{{ t('copy.drawdown') }}</th><th v-if="result.principal_exit_policy">{{ t('copy.status') }}</th></tr></thead><tbody><tr v-for="item in result.cases" :key="`${item.variant}-${item.exit_policy || ''}-${item.cost_case}`"><td>{{ item.variant }}</td><td v-if="result.principal_exit_policy">{{ item.exit_policy }}</td><td>{{ label('cost', item.cost_case) }}</td><td>{{ pct(item.periods.full?.annualized_return) }}</td><td>{{ pct(item.periods.full?.maximum_drawdown) }}</td><td v-if="result.principal_exit_policy" :title="item.blocking_reason">{{ item.status === 'blocked' ? item.blocking_reason : t('copy.complete') }}</td></tr></tbody></table></div>
        <section v-if="result.sizing_experiment">
          <h3>{{ t('copy.usSizingTitle') }}</h3>
          <p>{{ t('copy.usSizingExplanation') }}</p>
          <div class="table-wrap"><table><thead><tr><th>{{ t('copy.sizingPolicy') }}</th><th>{{ t('copy.costs') }}</th><th>{{ t('copy.cumulative') }}</th><th>{{ t('copy.annualized') }}</th><th>{{ t('copy.sharpe') }}</th><th>{{ t('copy.drawdown') }}</th><th>{{ t('copy.annualTurnover') }}</th><th>{{ t('copy.exposureCash') }}</th><th>{{ t('copy.costInitialCapital') }}</th></tr></thead><tbody>
            <tr v-for="item in result.sizing_experiment.cases" :key="`${item.sizing_policy}-${item.cost_case}`">
              <td>{{ t(item.sizing_policy === 'fixed_16pct' ? 'copy.sizingOriginal' : 'copy.sizingReduced') }}</td><td>{{ label('cost', item.cost_case) }}</td><td>{{ pct(item.periods.full?.total_return) }}</td><td>{{ pct(item.periods.full?.annualized_return) }}</td><td>{{ number(item.periods.full?.sharpe_ratio, { minimumFractionDigits: 2, maximumFractionDigits: 2 }) }}</td><td>{{ pct(item.periods.full?.maximum_drawdown) }}</td><td>{{ number(item.periods.full?.annualized_turnover, { minimumFractionDigits: 2, maximumFractionDigits: 2 }) }}</td><td>{{ pct(item.periods.full?.average_exposure) }} / {{ pct(item.average_cash_fraction) }}</td><td>{{ item.status === 'blocked' ? item.blocking_reason : pct(item.diagnostics?.cash_identity.direct_cost_initial_capital_ratio) }}</td>
            </tr>
          </tbody></table></div>
          <small>{{ t('copy.fourCaseEvidence') }}</small>
        </section>
        <section v-if="result.optimization">
          <h3>{{ t('copy.singleEntryTitle') }}</h3>
          <p>{{ t('copy.singleEntryExplanation') }}</p>
          <div class="table-wrap"><table><thead><tr><th>{{ t('copy.entryPolicy') }}</th><th>{{ t('copy.costs') }}</th><th>{{ t('copy.annualized') }}</th><th>{{ t('copy.drawdown') }}</th><th>{{ t('copy.annualizedTurnover') }}</th><th>{{ t('copy.averageExposure') }}</th><th>{{ t('copy.repeatBuys') }}</th><th>{{ t('copy.costInitialCapital') }}</th></tr></thead><tbody>
            <tr v-for="item in result.optimization.cases" :key="`${item.entry_policy}-${item.cost_case}`">
              <td>{{ t(item.entry_policy === 'signal_level' ? 'copy.entryOriginal' : 'copy.entryOnce') }}</td><td>{{ label('cost', item.cost_case) }}</td><td>{{ pct(item.periods.full?.annualized_return) }}</td><td>{{ pct(item.periods.full?.maximum_drawdown) }}</td><td>{{ number(item.periods.full?.annualized_turnover, { minimumFractionDigits: 2, maximumFractionDigits: 2 }) }}</td><td>{{ pct(item.periods.full?.average_exposure) }}</td><td>{{ item.diagnostics?.same_episode_repeat_buys ?? '—' }}</td><td>{{ item.status === 'blocked' ? item.blocking_reason : pct(item.diagnostics?.cash_identity.direct_cost_initial_capital_ratio) }}</td>
            </tr>
          </tbody></table></div>
          <small>{{ t('copy.costRatioExplanation') }}</small>
        </section>
      </article>
    </section>
    <section class="panel compact-panel annualized-slot"><span>{{ t('copy.annualizedReturn') }} · {{ strategy.annualization?.scope ? label('scope', strategy.annualization.scope) : t('copy.notEstablished') }}</span><strong>{{ separateMarkets ? t('copy.byMarket') : strategy.annualization?.value == null ? t('copy.unavailable') : pct(strategy.annualization.value) }}</strong><p>{{ strategy.annualization?.short_sample ? t('copy.shortSampleWarning') : '' }} {{ strategy.annualization?.reason }} {{ date(strategy.annualization?.data_start) }} — {{ date(strategy.annualization?.data_end) }}<template v-if="strategy.annualization?.sessions"> · {{ t('copy.sessions', { count: number(strategy.annualization.sessions) }) }}</template></p><small>{{ strategy.annualization?.cost_basis }}</small><div v-if="strategy.latest_run?.data_versions?.length">{{ t('copy.inputVersions') }}<RouterLink v-for="version in strategy.latest_run.data_versions" :key="version" :to="{ path: '/data', query: { version } }"><code>{{ version.slice(0, 12) }}</code> </RouterLink></div></section>
    <section class="detail-grid">
      <article class="panel thesis-panel"><div class="section-title"><div><small>{{ t('copy.thesisCaption') }}</small><h2>{{ t('copy.thesis') }}</h2></div></div><MarkdownBlock :content="strategy.thesis_md" /></article>
      <article v-if="!separateMarkets" class="panel"><div class="section-title"><div><small>{{ t('copy.evidenceCaption') }}</small><h2>{{ t('copy.latestMetrics') }}</h2></div></div><div class="metric-list"><div v-for="metric in metrics" :key="`${metric.scope}-${metric.name}`"><span>{{ label('metric', metric.name) }}</span><strong :class="{ loss: metric.value < 0 }">{{ displayMetric(metric) }}</strong><small>{{ label('scope', metric.scope) }}<template v-if="metric.benchmark"> · {{ metric.benchmark }}</template></small></div></div></article>
    </section>
    <section v-if="!separateMarkets" class="panel chart-panel"><div class="section-title"><div><small>{{ t('copy.metricProfileCaption') }}</small><h2>{{ t('copy.metricProfile') }}</h2></div><span>{{ t('copy.scaleNote') }}</span></div><MetricChart :metrics="metrics" /></section>
    <section class="panel"><div class="section-title"><div><small>{{ t('copy.progressCaption') }}</small><h2>{{ t('copy.progress') }}</h2></div></div><div class="timeline progress-timeline" tabindex="0" role="region" :aria-label="t('copy.progressA11y')"><div v-for="item in progress" :key="item.id" :class="['timeline-item', item.status]"><i /><div><div><strong>{{ item.title }}</strong><StatusBadge :status="item.status" /></div><time :datetime="item.occurred_at">{{ progressDate(item.occurred_at) }}</time><p>{{ item.detail }}</p><small>{{ label('type', item.stage) }}</small></div></div><p v-if="!progress.length" class="empty-state">{{ t('copy.noProgress') }}</p></div></section>
    <section class="panel"><div class="section-title"><div><small>{{ t('copy.runHistory') }}</small><h2>{{ t('copy.researchRuns') }}</h2></div></div><div class="table-wrap"><table><thead><tr><th>{{ t('copy.date') }}</th><th>{{ t('copy.type') }}</th><th>{{ t('copy.status') }}</th><th>{{ t('copy.summary') }}</th><th>{{ t('copy.metricCount') }}</th></tr></thead><tbody><tr v-for="run in strategy.runs" :key="run.id"><td>{{ date(run.as_of_date) }}</td><td>{{ label('type', run.run_type) }}</td><td><StatusBadge :status="run.status" /></td><td>{{ run.summary }}</td><td>{{ number(run.metrics.length) }}</td></tr></tbody></table></div></section>
    <section class="detail-grid">
      <article class="panel"><div class="section-title"><div><small>{{ t('copy.reportsCaption') }}</small><h2>{{ t('copy.researchReports') }}</h2></div></div><RouterLink class="report-row" v-for="report in strategy.reports" :key="report.id" :to="{ path: '/reports', query: { report: report.id, strategy: strategy.id } }"><div><strong>{{ report.title }}</strong><small>{{ label('type', report.report_type) }}</small></div><time>{{ date(report.as_of_date) }}</time></RouterLink></article>
      <article class="panel"><div class="section-title"><div><small>{{ t('copy.notesCaption') }}</small><h2>{{ t('copy.relatedNotes') }}</h2></div></div><div v-if="!strategy.notes.length" class="empty-state">{{ t('copy.noLinkedNotes') }}</div><div class="note-row" v-for="note in strategy.notes" :key="note.id"><p>{{ note.original_text }}</p><div><StatusBadge :status="note.status" /><span>{{ note.recommendation }}</span></div></div></article>
    </section>
  </div>
  <div v-else class="page-wrap"><div v-if="error" class="form-error" role="alert">{{ errorText(error) }}</div><div v-else class="loading-state">{{ t('copy.loadingStrategy') }}</div></div>
</template>
