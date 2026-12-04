<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { api } from '../api'
import { useRoute, useRouter } from 'vue-router'
import { markets } from '../markets'
import StatusBadge from '../components/StatusBadge.vue'
import { useLiveStore } from '../stores/live'
import { marketSearchNames, useDisplay } from '../i18n'

const { t, label, date, timestamp, number, percent, errorText } = useDisplay()

const data = ref<any>(null)
const error = ref<unknown>(null)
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
  try { data.value = archived.value ? { strategies: await api('/strategies?archived=true') } : await api('/dashboard'); error.value = null }
  catch (reason) { error.value = reason }
}

const strategies = computed(() => (data.value?.strategies || []).filter((row: any) => {
  const text = `${row.display_name} ${row.code} ${row.summary} ${row.market} ${marketSearchNames(row.market)}`.toLowerCase()
  const filter = statusFilters[status.value as keyof typeof statusFilters]
  return text.includes(query.value.toLowerCase()) && (!filter || filter.test(row.status)) && (market.value === 'all' || row.market === market.value)
}))

function keyMetric(row: any) {
  const metrics = row.latest_run?.metrics || []
  return metrics.find((item: any) => item.value !== null && ['annualized_return', 'oos_total_return', 'total_return', 'baseline_cumulative_return'].includes(item.name)) || metrics[0]
}

function metricText(metric: any) {
  if (!metric) return t('copy.baselinePending')
  if (metric.value == null) return metric.text_value ?? '—'
  if (metric.unit === 'ratio') return percent(metric.value, 1)
  const value = number(metric.value, { maximumFractionDigits: 8 })
  return metric.unit === 'count' ? t('copy.itemCount', { count: value }) : value
}

onMounted(load)
watch(() => live.revision, load)
watch(archived, load)
</script>

<template>
  <div class="page-wrap">
    <header class="page-header hero-header">
      <div><div class="eyebrow">{{ t(archived ? 'copy.frozenLibraryCaption' : 'copy.libraryCaption') }}</div><h1>{{ t(archived ? 'copy.frozenStrategies' : 'copy.strategyLibrary') }}</h1><p>{{ t(archived ? 'copy.frozenIntro' : 'copy.libraryIntro') }}</p></div>
      <div v-if="data?.generated_at" class="asof">{{ t('copy.pageUpdated') }}<br /><strong>{{ date(data.generated_at) }}</strong></div>
    </header>
    <div v-if="error" class="form-error" role="alert">{{ errorText(error) }}</div>
    <section v-if="data && !archived" class="summary-strip">
      <div><span>{{ t('copy.activeStrategies') }}</span><strong>{{ number(data.counts.strategies) }}</strong></div>
      <div><span>{{ t('copy.frozen') }}</span><strong>{{ number(data.counts.archived) }}</strong></div>
      <div><span>{{ t('copy.shadow') }}</span><strong>{{ number(data.counts.shadow) }}</strong></div>
      <div><span>{{ t('copy.paperRuns') }}</span><strong>{{ number(data.counts.paper) }}</strong></div>
      <div><span>{{ t('copy.unacknowledged') }}</span><strong>{{ number(data.counts.unacknowledged_alerts) }}</strong></div>
      <div class="risk-cell"><span>{{ t('copy.killSwitch') }}</span><strong>{{ t(data.execution.global_kill_switch ? 'copy.locked' : 'copy.unlocked') }}</strong></div>
    </section>
    <nav class="market-tabs" :aria-label="t('copy.marketCategories')">
      <button type="button" :class="{ selected: market === 'all' }" :aria-pressed="market === 'all'" @click="chooseMarket('all')">{{ t('copy.all') }} <span>{{ number(marketCount('all')) }}</span></button>
      <button v-for="item in markets" :key="item.value" type="button" :class="{ selected: market === item.value }" :aria-pressed="market === item.value" @click="chooseMarket(item.value)">{{ label('market', item.value) }} <span>{{ number(marketCount(item.value)) }}</span></button>
    </nav>
    <p v-if="market === 'Both'" class="market-help">{{ t('copy.bothHelp') }}</p>
    <section class="toolbar">
      <input v-model="query" class="search" :aria-label="t('copy.search')" :placeholder="t('copy.search')" />
      <select v-model="status" :aria-label="t('copy.allStages')"><option value="all">{{ t('copy.allStages') }}</option><option value="Research">{{ t('copy.research') }}</option><option value="Observation">{{ t('copy.observation') }}</option><option value="Forward">{{ t('copy.forward') }}</option><option value="Failed">{{ t('copy.failed') }}</option><option value="Frozen">{{ t('copy.frozen') }}</option></select>
    </section>
    <section class="strategy-grid">
      <RouterLink v-for="row in strategies" :key="row.id" :to="`/strategies/${row.id}`" class="strategy-card">
        <div class="strategy-card-top"><span class="strategy-code">{{ row.code }}</span><StatusBadge :status="row.status" /></div>
        <h2>{{ row.display_name }}</h2>
        <p>{{ row.summary }}</p>
        <p v-for="notice in row.evidence_notices || []" :key="notice.id" class="form-error">{{ t('copy.usAuditRetention', { title: notice.title }) }}</p>
        <p v-if="archived">{{ row.archive_reason }}</p>
        <div class="strategy-meta"><span>{{ label('market', row.market) }}</span><span>{{ label('asset', row.asset_class) }}</span><span>{{ row.current_version }}</span></div>
        <div v-if="row.annualization?.scope === 'separate_markets'" class="annualized-slot"><span>{{ t('copy.primaryAfterCosts') }}</span><strong v-for="(result, key) in row.market_results" :key="key">{{ label('market', String(key)) }} · {{ result.metrics ? percent(result.metrics.annualized_return) : t('copy.dataSettlementBlocked') }}</strong><small>{{ t(row.market_results.CN ? 'copy.separateMarketResults' : 'copy.onlyUsRun') }} {{ t('copy.pendingOos') }}</small></div>
        <template v-else><div class="strategy-result"><small>{{ t('copy.latestResult') }}</small><strong>{{ row.latest_run?.status === 'paused_missing_data' ? t('copy.moreData') : metricText(keyMetric(row)) }}</strong></div>
        <div class="annualized-slot"><span>{{ t('copy.annualizedReturn') }}</span><strong>{{ row.annualization?.value == null ? t('copy.unavailable') : percent(row.annualization.value) }}</strong><small>{{ row.annualization?.short_sample ? t('copy.shortAnnualization') : row.annualization?.scope ? label('scope', row.annualization.scope) : '' }} · {{ row.annualization?.sessions ? t('copy.sessions', { count: number(row.annualization.sessions) }) : row.annualization?.reason }}</small></div></template>
        <p v-if="row.latest_run?.run_type?.startsWith('tail_momentum_')">{{ row.latest_run.summary }}</p>
        <div class="card-foot"><span>{{ row.latest_run?.data_end ? t('copy.dataThrough', { date: date(row.latest_run.data_end) }) : row.latest_run?.as_of_date ? date(row.latest_run.as_of_date) : t('copy.noRunDate') }}</span><span>{{ t('copy.viewResearch') }}</span></div>
      </RouterLink>
    </section>
    <div v-if="data && !strategies.length" class="empty-state">{{ t(archived ? 'copy.noFrozen' : 'copy.noMatching') }}</div>
    <section v-if="data?.jobs?.length" class="panel compact-panel">
      <div class="section-title"><div><small>{{ t('copy.operations') }}</small><h2>{{ t('copy.scheduledJobs') }}</h2></div><RouterLink to="/system">{{ t('copy.viewSystem') }}</RouterLink></div>
      <div class="job-row" v-for="job in data.jobs" :key="job.id"><StatusBadge :status="job.status" /><strong>{{ job.display_name }}</strong><span>{{ job.message }}</span><time>{{ timestamp(job.last_finished_at, true, false) }}</time></div>
    </section>
  </div>
</template>
