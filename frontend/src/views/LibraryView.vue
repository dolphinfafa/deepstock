<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { api } from '../api'
import { useRoute, useRouter } from 'vue-router'
import { markets, marketLabel } from '../markets'
import StatusBadge from '../components/StatusBadge.vue'
import { useLiveStore } from '../stores/live'

const data = ref<any>(null)
const error = ref('')
const query = ref('')
const status = ref('all')
const statusFilters = {
  Research: /research|\u7814\u7a76/i,
  Observation: /observation|\u89c2\u5bdf/i,
  Forward: /forward|\u524d\u5411/i,
  Failed: /failed|\u672a\u901a\u8fc7/i,
  Frozen: /frozen|\u51bb\u7ed3/i,
}
const live = useLiveStore()
const route = useRoute()
const router = useRouter()
const market = computed(() => markets.some((item) => item.value === route.query.market) ? String(route.query.market) : 'all')
const archived = computed(() => route.name === 'frozen-library')

function chooseMarket(value: string) {
  const next = { ...route.query }
  if (value === 'all') delete next.market
  else next.market = value
  router.replace({ query: next })
}

function marketCount(value: string) {
  return (data.value?.strategies || []).filter((row: any) => value === 'all' || row.market === value).length
}

async function load() {
  try { data.value = archived.value ? { strategies: await api('/strategies?archived=true') } : await api('/dashboard'); error.value = '' }
  catch (reason: any) { error.value = reason.message }
}

const strategies = computed(() => (data.value?.strategies || []).filter((row: any) => {
  const text = `${row.display_name} ${row.code} ${row.summary} ${row.market} ${marketLabel(row.market)}`.toLowerCase()
  const filter = statusFilters[status.value as keyof typeof statusFilters]
  return text.includes(query.value.toLowerCase()) && (!filter || filter.test(row.status)) && (market.value === 'all' || row.market === market.value)
}))

function keyMetric(row: any) {
  const metrics = row.latest_run?.metrics || []
  return metrics.find((item: any) => item.value !== null && ['annualized_return', 'oos_total_return', 'total_return', 'baseline_cumulative_return'].includes(item.name)) || metrics[0]
}

function metricText(metric: any) {
  if (!metric) return 'Baseline pending'
  if (metric.unit === 'ratio') return `${(metric.value * 100).toFixed(1)}%`
  return `${metric.value ?? metric.text_value} ${metric.unit === 'count' ? 'items' : ''}`
}

onMounted(load)
watch(() => live.revision, load)
watch(archived, load)
</script>

<template>
  <div class="page-wrap">
    <header class="page-header hero-header">
      <div><div class="eyebrow">{{ archived ? 'FROZEN STRATEGY ARCHIVE' : 'STRATEGY RESEARCH LIBRARY' }}</div><h1>{{ archived ? 'Frozen Strategies' : 'Strategy Research Library' }}</h1><p>{{ archived ? 'Paused strategies retain their designs, progress, and historical reports. They return to the main library when research resumes.' : 'Every strategy follows the same evidence standards. Decisions depend on more than a single backtest.' }}</p></div>
      <div v-if="data?.generated_at" class="asof">Page updated<br /><strong>{{ data.generated_at.slice(0, 10) }}</strong></div>
    </header>
    <div v-if="error" class="form-error">{{ error }}</div>
    <section v-if="data && !archived" class="summary-strip">
      <div><span>Active strategies</span><strong>{{ data.counts.strategies }}</strong></div>
      <div><span>Frozen</span><strong>{{ data.counts.archived }}</strong></div>
      <div><span>Shadow observation</span><strong>{{ data.counts.shadow }}</strong></div>
      <div><span>Paper runs</span><strong>{{ data.counts.paper }}</strong></div>
      <div><span>Unacknowledged alerts</span><strong>{{ data.counts.unacknowledged_alerts }}</strong></div>
      <div class="risk-cell"><span>Live kill switch</span><strong>{{ data.execution.global_kill_switch ? 'Locked' : 'Unlocked' }}</strong></div>
    </section>
    <nav class="market-tabs" aria-label="Strategy market categories">
      <button type="button" :class="{ selected: market === 'all' }" :aria-pressed="market === 'all'" @click="chooseMarket('all')">All <span>{{ marketCount('all') }}</span></button>
      <button v-for="item in markets" :key="item.value" type="button" :class="{ selected: market === item.value }" :aria-pressed="market === item.value" @click="chooseMarket(item.value)">{{ item.label }} <span>{{ marketCount(item.value) }}</span></button>
    </nav>
    <p v-if="market === 'Both'" class="market-help">Both includes strategies explicitly researched in US equities and A-shares. Validation is tracked separately for each market.</p>
    <section class="toolbar">
      <input v-model="query" class="search" placeholder="Search strategies, markets, or research topics…" />
      <select v-model="status"><option value="all">All stages</option><option>Research</option><option>Observation</option><option>Forward</option><option>Failed</option><option>Frozen</option></select>
    </section>
    <section class="strategy-grid">
      <RouterLink v-for="row in strategies" :key="row.id" :to="`/strategies/${row.id}`" class="strategy-card">
        <div class="strategy-card-top"><span class="strategy-code">{{ row.code }}</span><StatusBadge :status="row.status" /></div>
        <h2>{{ row.display_name }}</h2>
        <p>{{ row.summary }}</p>
        <p v-for="notice in row.evidence_notices || []" :key="notice.id" class="form-error">{{ notice.title }}. US equity metrics are retained for historical audit.</p>
        <p v-if="archived">{{ row.archive_reason }}</p>
        <div class="strategy-meta"><span>{{ marketLabel(row.market) }}</span><span>{{ row.asset_class }}</span><span>{{ row.current_version }}</span></div>
        <div v-if="row.annualization?.scope === 'separate_markets'" class="annualized-slot"><span>Annualized after costs · Fixed primary candidate</span><strong v-for="(result, key) in row.market_results" :key="key">{{ marketLabel(String(key)) }} · {{ result.metrics ? `${(result.metrics.annualized_return * 100).toFixed(2)}%` : 'Data or settlement blocked' }}</strong><small>{{ row.market_results.CN ? 'Results are computed separately by market.' : 'This run covers US equities only. See the original report for A-share history.' }} Retrospective diagnostic. Prospective out-of-sample evidence is pending.</small></div>
        <template v-else><div class="strategy-result"><small>Latest key result</small><strong>{{ row.latest_run?.status === 'paused_missing_data' ? 'More data required' : metricText(keyMetric(row)) }}</strong></div>
        <div class="annualized-slot"><span>Annualized return</span><strong>{{ row.annualization?.value == null ? 'Unavailable' : `${(row.annualization.value * 100).toFixed(2)}%` }}</strong><small>{{ row.annualization?.short_sample ? 'Indicative short-sample annualization' : row.annualization?.scope || '' }} · {{ row.annualization?.sessions ? `${row.annualization.sessions} sessions` : row.annualization?.reason }}</small></div></template>
        <p v-if="row.latest_run?.run_type?.startsWith('tail_momentum_')">{{ row.latest_run.summary }}</p>
        <div class="card-foot"><span>{{ row.latest_run?.data_end ? `Data through ${row.latest_run.data_end}` : row.latest_run?.as_of_date || 'No run date available' }}</span><span>View full research →</span></div>
      </RouterLink>
    </section>
    <div v-if="data && !strategies.length" class="empty-state">{{ archived ? 'No frozen strategies.' : 'No matching strategies.' }}</div>
    <section v-if="data?.jobs?.length" class="panel compact-panel">
      <div class="section-title"><div><small>OPERATIONS</small><h2>Scheduled jobs</h2></div><RouterLink to="/system">View system status</RouterLink></div>
      <div class="job-row" v-for="job in data.jobs" :key="job.id"><StatusBadge :status="job.status" /><strong>{{ job.display_name }}</strong><span>{{ job.message }}</span><time>{{ job.last_finished_at?.slice(0, 16).replace('T', ' ') }}</time></div>
    </section>
  </div>
</template>
