<script setup lang="ts">
import { onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { api } from '../api'
import MarkdownBlock from '../components/MarkdownBlock.vue'
import { useDisplay } from '../i18n'

const { t, label, date, number, errorText } = useDisplay()

const route = useRoute(), router = useRouter()
const data = ref<any>(null), detail = ref<any>(null), preview = ref<any>(null), error = ref<unknown>(null)
const market = ref(''), provider = ref(''), node = ref(''), status = ref(''), layer = ref('clean')
const offset = ref(0), rowOffset = ref(0)
const audits = ref<any[]>([])

async function load() {
  try {
    const query = new URLSearchParams({ offset: String(offset.value), limit: '50' })
    for (const [key, value] of Object.entries({ market: market.value, provider: provider.value, node: node.value, status: status.value })) if (value) query.set(key, value)
    data.value = await api(`/data?${query}`)
    error.value = null
  } catch (reason) { error.value = reason }
}
async function choose(id: string) { await router.replace({ query: { version: id } }) }
async function showDetail() {
  if (!route.query.version) { detail.value = null; return }
  try { detail.value = await api(`/data/${route.query.version}`); rowOffset.value = 0; await loadPreview() }
  catch (reason) { error.value = reason }
}
async function loadPreview() {
  if (!detail.value) return
  try { preview.value = await api(`/data/${detail.value.id}/preview?layer=${layer.value}&offset=${rowOffset.value}&limit=50`); error.value = null }
  catch (reason) { preview.value = null; error.value = reason }
}
watch([market, provider, node, status], () => { offset.value = 0; load() })
watch(offset, load)
watch(() => route.query.version, showDetail)
watch(layer, () => { rowOffset.value = 0; loadPreview() })
watch(rowOffset, loadPreview)
onMounted(async () => { await load(); await showDetail(); try { audits.value = (await api<{ reports: any[] }>('/data-audits')).reports } catch (reason) { error.value = reason } })
</script>

<template>
  <div class="page-wrap">
    <header class="page-header"><div><div class="eyebrow">{{ t('copy.dataLineage') }}</div><h1>{{ t('copy.dataCenter') }}</h1><p>{{ t('copy.dataIntro') }}</p></div><span class="asof">{{ t('copy.versions', { count: number(data?.total ?? 0) }) }}</span></header>
    <div v-if="error" class="form-error" role="alert">{{ errorText(error) }}</div>
    <section v-if="audits.length" class="panel"><h2>{{ t('copy.auditStudy') }}</h2><p>{{ t('copy.auditIntro') }}</p><details v-for="audit in audits" :key="audit.id"><summary>{{ t('copy.auditSummary', { date: date(audit.as_of_date), version: audit.sdk_version, status: label('status', audit.status), requests: number(audit.actual_requests), exceedances: number(audit.threshold_exceedances) }) }}</summary><MarkdownBlock :content="audit.report_md" /></details></section>
    <section class="toolbar data-filters">
      <select v-model="market" :aria-label="t('copy.allMarkets')"><option value="">{{ t('copy.allMarkets') }}</option><option value="US">{{ t('copy.usEquities') }}</option><option value="CN">{{ t('copy.aShares') }}</option><option value="Both">{{ t('copy.both') }}</option></select>
      <select v-model="provider" :aria-label="t('copy.allSources')"><option value="">{{ t('copy.allSources') }}</option><option v-for="p in data?.providers" :key="p">{{ p }}</option></select>
      <select v-model="node" :aria-label="t('copy.allNodes')"><option value="">{{ t('copy.allNodes') }}</option><option v-for="n in data?.nodes" :key="n">{{ n }}</option></select>
      <select v-model="status" :aria-label="t('copy.allQuality')"><option value="">{{ t('copy.allQuality') }}</option><option value="ready">{{ t('copy.ready') }}</option><option value="blocked">{{ t('copy.quarantined') }}</option><option value="evidence">{{ t('copy.rawOnly') }}</option></select>
    </section>
    <section class="panel"><div class="table-wrap"><table><thead><tr><th>{{ t('copy.dataFile') }}</th><th>{{ t('copy.marketSource') }}</th><th>{{ t('copy.node') }}</th><th>{{ t('copy.coverage') }}</th><th>{{ t('copy.cleanRows') }}</th><th>{{ t('copy.quality') }}</th></tr></thead><tbody><tr v-for="item in data?.items" :key="item.id" class="data-row" :class="{ selected: detail?.id === item.id }" @click="choose(item.id)"><td><button class="link-button" @click.stop="choose(item.id)">{{ item.source_name }}</button><br /><code>{{ item.id.slice(0, 12) }}</code></td><td>{{ label('market', item.market) }} · {{ item.provider }}</td><td>{{ item.node }}</td><td>{{ date(item.data_start) }} → {{ date(item.data_end) }}</td><td>{{ number(item.rows) }}</td><td :class="{ loss: item.status === 'blocked' }">{{ label('status', item.status) }}<br /><small>{{ t('copy.qualityIssues', { issues: number(item.quality.invalid_rows ?? 0), gaps: number(item.quality.missing_sessions ?? 0) }) }}</small></td></tr></tbody></table></div><div class="data-pagination"><button :disabled="offset === 0" @click="offset -= 50">{{ t('copy.previous') }}</button><span>{{ number(offset + 1) }} / {{ number(data?.total ?? 0) }}</span><button :disabled="offset + 50 >= (data?.total || 0)" @click="offset += 50">{{ t('copy.next') }}</button></div></section>
    <template v-if="detail">
      <section class="panel"><div class="section-title"><div><small>{{ t('copy.immutableVersion') }}</small><h2>{{ detail.source_name }}</h2></div><span>{{ label('status', detail.status) }}</span></div><div class="data-contract"><div><span>{{ t('copy.version') }}</span><code>{{ detail.id }}</code></div><div><span>{{ t('copy.rawHash') }}</span><code>{{ detail.raw_sha256 || '—' }}</code></div><div><span>{{ t('copy.cleanHash') }}</span><code>{{ detail.clean_sha256 || t('copy.noCleanFile') }}</code></div><div><span>{{ t('copy.sourceEvidence') }}</span><strong>{{ detail.origin }}</strong></div><div><span>{{ t('copy.ruleVersion') }}</span><strong>{{ detail.rules }}</strong></div><div><span>{{ t('copy.license') }}</span><strong>{{ t(detail.preview_allowed ? 'copy.localPreview' : 'copy.metadataOnly') }}</strong></div></div><h3>{{ t('copy.qualityReport') }}</h3><ul><li v-for="issue in detail.quality.issues" :key="issue">{{ issue }}</li><li v-if="!detail.quality.issues?.length">{{ t('copy.qualityPassed') }}</li></ul><p>{{ t('copy.qualityCounts', { modified: number(detail.quality.modified_rows ?? 0), duplicates: number(detail.quality.duplicate_rows ?? 0), invalid: number(detail.quality.invalid_rows ?? 0) }) }}</p><details><summary>{{ t('copy.fullContract') }}</summary><pre>{{ JSON.stringify({ contract: detail.contract, quality: detail.quality }, null, 2) }}</pre></details><p>{{ t('copy.relatedResearch', { runs: detail.research_runs.join(', ') || t('copy.noLinkedRuns') }) }}</p></section>
      <section class="panel"><div class="section-title"><div><small>{{ t('copy.rawToClean') }}</small><h2>{{ t('copy.dataPreview') }}</h2></div><nav class="market-tabs"><button :class="{ selected: layer === 'raw' }" @click="layer = 'raw'">{{ t('copy.raw') }}</button><button :class="{ selected: layer === 'clean' }" @click="layer = 'clean'">{{ t('copy.clean') }}</button></nav></div><p>{{ t('copy.previewInstructions') }}</p><p v-if="preview?.reason">{{ preview.reason }}</p><div v-else class="table-wrap"><table><thead><tr><th v-for="column in preview?.columns" :key="column">{{ column }}</th></tr></thead><tbody><tr v-for="(row, index) in preview?.rows" :key="index"><td v-for="column in preview?.columns" :key="column">{{ typeof row[column] === 'object' ? JSON.stringify(row[column]) : row[column] }}</td></tr></tbody></table></div><div v-if="preview?.rows?.length" class="data-pagination"><button :disabled="rowOffset === 0" @click="rowOffset -= 50">{{ t('copy.previousRows') }}</button><span>{{ t('copy.fromRow', { row: number(rowOffset + 1) }) }}</span><button :disabled="preview.rows.length < 50" @click="rowOffset += 50">{{ t('copy.nextRows') }}</button></div></section>
    </template>
  </div>
</template>
