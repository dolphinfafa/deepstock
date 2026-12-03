<script setup lang="ts">
import { onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { api } from '../api'
import MarkdownBlock from '../components/MarkdownBlock.vue'

const route = useRoute(), router = useRouter()
const data = ref<any>(null), detail = ref<any>(null), preview = ref<any>(null), error = ref('')
const market = ref(''), provider = ref(''), node = ref(''), status = ref(''), layer = ref('clean')
const offset = ref(0), rowOffset = ref(0)
const audits = ref<any[]>([])

async function load() {
  try {
    const query = new URLSearchParams({ offset: String(offset.value), limit: '50' })
    for (const [key, value] of Object.entries({ market: market.value, provider: provider.value, node: node.value, status: status.value })) if (value) query.set(key, value)
    data.value = await api(`/data?${query}`)
    error.value = ''
  } catch (reason: any) { error.value = reason.message }
}
async function choose(id: string) { await router.replace({ query: { version: id } }) }
async function showDetail() {
  if (!route.query.version) { detail.value = null; return }
  try { detail.value = await api(`/data/${route.query.version}`); rowOffset.value = 0; await loadPreview() }
  catch (reason: any) { error.value = reason.message }
}
async function loadPreview() {
  if (!detail.value) return
  try { preview.value = await api(`/data/${detail.value.id}/preview?layer=${layer.value}&offset=${rowOffset.value}&limit=50`); error.value = '' }
  catch (reason: any) { preview.value = null; error.value = reason.message }
}
watch([market, provider, node, status], () => { offset.value = 0; load() })
watch(offset, load)
watch(() => route.query.version, showDetail)
watch(layer, () => { rowOffset.value = 0; loadPreview() })
watch(rowOffset, loadPreview)
onMounted(async () => { await load(); await showDetail(); try { audits.value = (await api<{ reports: any[] }>('/data-audits')).reports } catch (reason: any) { error.value = reason.message } })
</script>

<template>
  <div class="page-wrap">
    <header class="page-header"><div><div class="eyebrow">DATA LINEAGE & QUALITY</div><h1>Data Center</h1><p>Raw snapshots preserve evidence. Cleaned versions record changes, and backtests pin their input versions. Missing quotes are never interpolated.</p></div><span class="asof">{{ data?.total || 0 }} versions</span></header>
    <div v-if="error" class="form-error">{{ error }}</div>
    <section v-if="audits.length" class="panel"><h2>Independent data-source quality study</h2><p>The easy-tdx study independently validates A-share data. Quotes with unverified licensing are excluded from row previews.</p><details v-for="audit in audits" :key="audit.id"><summary>{{ audit.as_of_date }} · easy-tdx {{ audit.sdk_version }} · {{ audit.status }} · {{ audit.actual_requests }} requests · {{ audit.threshold_exceedances }} above threshold</summary><MarkdownBlock :content="audit.report_md" /></details></section>
    <section class="toolbar data-filters">
      <select v-model="market"><option value="">All markets</option><option value="US">US equities</option><option value="CN">A-shares</option><option value="Both">Both</option></select>
      <select v-model="provider"><option value="">All sources</option><option v-for="p in data?.providers" :key="p">{{ p }}</option></select>
      <select v-model="node"><option value="">All nodes</option><option v-for="n in data?.nodes" :key="n">{{ n }}</option></select>
      <select v-model="status"><option value="">All quality states</option><option value="ready">Ready</option><option value="blocked">Blocked / quarantined</option><option value="evidence">Raw evidence only</option></select>
    </section>
    <section class="panel"><div class="table-wrap"><table><thead><tr><th>Data file / version</th><th>Market · Source</th><th>Node</th><th>Coverage</th><th>Clean rows</th><th>Quality</th></tr></thead><tbody><tr v-for="item in data?.items" :key="item.id" class="data-row" :class="{ selected: detail?.id === item.id }" @click="choose(item.id)"><td><button class="link-button" @click.stop="choose(item.id)">{{ item.source_name }}</button><br /><code>{{ item.id.slice(0, 12) }}</code></td><td>{{ item.market }} · {{ item.provider }}</td><td>{{ item.node }}</td><td>{{ item.data_start || '—' }} → {{ item.data_end || '—' }}</td><td>{{ item.rows.toLocaleString() }}</td><td :class="{ loss: item.status === 'blocked' }">{{ item.status }}<br /><small>{{ item.quality.invalid_rows || 0 }} Issues · {{ item.quality.missing_sessions || 0 }} Gaps</small></td></tr></tbody></table></div><div class="data-pagination"><button :disabled="offset === 0" @click="offset -= 50">Previous</button><span>{{ offset + 1 }} / {{ data?.total || 0 }}</span><button :disabled="offset + 50 >= (data?.total || 0)" @click="offset += 50">Next</button></div></section>
    <template v-if="detail">
      <section class="panel"><div class="section-title"><div><small>IMMUTABLE VERSION</small><h2>{{ detail.source_name }}</h2></div><span>{{ detail.status }}</span></div><div class="data-contract"><div><span>Version</span><code>{{ detail.id }}</code></div><div><span>Raw SHA-256</span><code>{{ detail.raw_sha256 || '—' }}</code></div><div><span>Clean SHA-256</span><code>{{ detail.clean_sha256 || 'No cleaned file available' }}</code></div><div><span>Source evidence</span><strong>{{ detail.origin }}</strong></div><div><span>Rule version</span><strong>{{ detail.rules }}</strong></div><div><span>License</span><strong>{{ detail.preview_allowed ? 'Local paginated preview available' : 'Metadata only. Market data stays on the licensed node.' }}</strong></div></div><h3>Quality report</h3><ul><li v-for="issue in detail.quality.issues" :key="issue">{{ issue }}</li><li v-if="!detail.quality.issues?.length">Current cleaning checks passed. Strategy entry still requires adequate coverage.</li></ul><p>Modified {{ detail.quality.modified_rows || 0 }} rows · Deduplicated {{ detail.quality.duplicate_rows || 0 }} rows · Quarantined {{ detail.quality.invalid_rows || 0 }} rows · Imputed quotes: 0</p><details><summary>Full contract and quality checks</summary><pre>{{ JSON.stringify({ contract: detail.contract, quality: detail.quality }, null, 2) }}</pre></details><p>Related research: {{ detail.research_runs.join(',') || 'No research run is linked. Legacy reports do not inherit new data lineage.' }}</p></section>
      <section class="panel"><div class="section-title"><div><small>RAW → CLEAN</small><h2>Data preview</h2></div><nav class="market-tabs"><button :class="{ selected: layer === 'raw' }" @click="layer = 'raw'">Raw</button><button :class="{ selected: layer === 'clean' }" @click="layer = 'clean'">Clean</button></nav></div><p>Switch views within one version. In the clean layer, _raw_row points to the source row and _quality_flags records changes. Quarantined rows remain in the quality report.</p><p v-if="preview?.reason">{{ preview.reason }}</p><div v-else class="table-wrap"><table><thead><tr><th v-for="column in preview?.columns" :key="column">{{ column }}</th></tr></thead><tbody><tr v-for="(row, index) in preview?.rows" :key="index"><td v-for="column in preview?.columns" :key="column">{{ typeof row[column] === 'object' ? JSON.stringify(row[column]) : row[column] }}</td></tr></tbody></table></div><div v-if="preview?.rows?.length" class="data-pagination"><button :disabled="rowOffset === 0" @click="rowOffset -= 50">Previous 50 rows</button><span>From row {{ rowOffset + 1 }} onward</span><button :disabled="preview.rows.length < 50" @click="rowOffset += 50">Next 50 rows</button></div></section>
    </template>
  </div>
</template>
