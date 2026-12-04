<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { api } from '../api'
import MarkdownBlock from '../components/MarkdownBlock.vue'
import { useDisplay } from '../i18n'

const { t, label, date, errorText } = useDisplay()

const error = ref<unknown>(null)
const reports = ref<any[]>([])
const selected = ref<any>(null)
const route = useRoute()
const router = useRouter()
const originStrategy = computed(() => typeof route.query.strategy === 'string' ? route.query.strategy : null)

async function open(id: string) {
  try {
    selected.value = await api(`/reports/${id}`)
    if (route.query.report !== id) await router.replace({ query: { ...route.query, report: id } })
    error.value = null
  } catch (reason) { error.value = reason }
}
async function load() {
  try {
    reports.value = await api('/reports')
    const id = typeof route.query.report === 'string' ? route.query.report : reports.value[0]?.id
    if (id) await open(id)
  } catch (reason) { error.value = reason }
}
onMounted(load)
watch(() => route.query.report, (id) => { if (typeof id === 'string' && id !== selected.value?.id) open(id) })
</script>

<template>
  <div class="page-wrap"><RouterLink v-if="originStrategy" class="back-link" :to="{ name: 'strategy', params: { id: originStrategy } }">{{ t('copy.strategyBack') }}</RouterLink><header class="page-header"><div><div class="eyebrow">{{ t('copy.researchArchive') }}</div><h1>{{ t('copy.researchReports') }}</h1><p>{{ t('copy.reportsIntro') }}</p></div></header>
    <div v-if="error" class="form-error" role="alert">{{ errorText(error) }}</div>
    <div class="report-layout"><aside class="report-list"><button v-for="report in reports" :key="report.id" :class="{ active: report.id === selected?.id }" @click="open(report.id)"><span>{{ report.title }}</span><small>{{ date(report.as_of_date) }} · {{ label('type', report.report_type) }}</small></button></aside><article class="panel report-reader" v-if="selected"><div class="report-reader-head"><div><small>{{ label('type', selected.report_type) }}</small><h2>{{ selected.title }}</h2></div><time>{{ date(selected.as_of_date) }}</time></div><section v-for="notice in selected.evidence_notices || []" :key="notice.id" class="form-error"><strong>{{ notice.title }}</strong><p>{{ notice.detail }}</p></section><MarkdownBlock :content="selected.content" collapsible-tables /></article></div>
  </div>
</template>
